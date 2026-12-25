"""One owner and one SQLite snapshot per action. Never cache a permission or file across calls."""

from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from subprocess import TimeoutExpired

from .. import media
from ..records import ref
from ..traits.index import POSITION, TraitIndex
from ..traits.language import negated
from ..traits.visual import field


def key(row):
    return row["id"], row["version"]


def require(ok, message="请核对本次发现操作"):
    if not ok:
        raise ValueError(message)


def position(row):
    return {k: row[k] for k in POSITION if k in row and k != "excerpt"}


def mode(asset):
    if asset["kind"] == "expression":
        return "expression"
    mime = asset.get("mime", "")
    return asset.get("medium") or (
        "sound"
        if mime == "audio/wav"
        else "image"
        if mime.startswith("image/")
        else "pdf"
        if mime == "application/pdf"
        else "text"
    )


def medium(asset):
    if asset.get("mime") == "audio/wav" or mode(asset) == "qq":
        return "sound"
    return "image" if mode(asset) == "image" else "text"


def attribution(row):
    assoc = row.get("association") or {}
    return dict(
        author=row.get("author"),
        proposed_by=assoc.get("proposed_by"),
        rewritten_by=assoc.get("rewritten_by"),
    )


def pick(row, reasons=(), **meta):
    # Pins, short evidence and retrieval constraints only. Render titles and previews afresh.
    return dict(target=ref(row), reasons=list(reasons), **meta)


@contextmanager
def snapshot(lib):
    if lib.db.in_transaction:  # final check inside the P2 write transaction
        yield Catalog(lib)
        return
    with lib.db:
        lib.db.execute("BEGIN")
        yield Catalog(lib)


class Catalog:
    def __init__(self, lib):
        self.lib = lib
        self.rows = {
            key(r): r
            for kind in ("asset", "span", "expression")
            for r in lib._current(kind)
            if not r.get("withdrawn")
        }
        self.favs = {
            r[0]: r[1]
            for r in lib.db.execute(
                "SELECT target,version FROM favorites WHERE owner=? AND active=1", (lib.owner,)
            )
        }
        self.notes = defaultdict(list)
        self.children = defaultdict(list)
        for row in self.rows.values():
            if row["kind"] == "span":
                self.children[key(row["asset"])].append(row)
            for link in row.get("sources", []):
                self.notes[key(link)].append(row)
        self.index = TraitIndex(lib)
        self.checked = {}
        self.files = {}
        if not hasattr(lib, "_verified_images"):
            lib._verified_images = OrderedDict()
        self.verified = lib._verified_images
        self.observations = {}
        self.jobs = {}
        if lib.traits_enabled:
            self.jobs = {
                (r[0], r[1]): r[2]
                for r in lib.db.execute(
                    "SELECT target,version,state FROM trait_jobs WHERE owner=?", (lib.owner,)
                )
            }

    def get(self, target, history=False):
        row = self.rows.get(key(target))
        if not row and history:
            try:
                row = self.lib._resolve(ref(target))
                if row["kind"] not in ("asset", "span", "expression") or row.get("withdrawn"):
                    return None
            except (LookupError, ValueError):
                return None
        return row

    def asset(self, row, history=False):
        return self.get(row["asset"], history) if "asset" in row else row

    def remember_image(self, k):
        self.verified[k] = None
        if len(self.verified) > 2048:
            self.verified.popitem(last=False)
        self.verified.move_to_end(k)

    def check_images(self, rows):
        """Parallelize cold local decodes. Keep DB access and decisions on this thread."""
        cold = {}
        for row in rows:
            a = self.asset(row)
            if not a or not a.get("mime", "").startswith("image/") or not a.get("sha256"):
                continue
            k = a["sha256"], a["mime"]
            if k not in self.files and k not in self.verified:
                cold[k] = a
        if len(cold) < 4:
            return
        with ThreadPoolExecutor(max_workers=4) as pool:
            batch = []
            for k, a in cold.items():
                try:
                    data = self.lib._bytes(a)
                except LookupError:
                    self.files[k] = False
                    continue
                batch.append((k, pool.submit(field, data, k[1], dict(x=0, y=0, w=1, h=1))))
                if len(batch) == 4:
                    self.finish_images(batch)
                    batch.clear()
            self.finish_images(batch)

    def finish_images(self, batch):
        for k, task in batch:
            try:
                task.result()
                self.remember_image(k)
                self.files[k] = True
            except (LookupError, ValueError, OSError, TimeoutExpired):
                self.files[k] = False

    def file_ok(self, row):
        if not row.get("sha256"):
            return True
        k = row["sha256"], row["mime"]
        if k not in self.files:
            try:
                data = self.lib._bytes(row)
                if k[1].startswith("image/"):
                    # _bytes rereads and checks the digest first on every request.
                    # Remember successful image decodes only, never a grant, pixel or media buffer.
                    if k not in self.verified:
                        field(data, k[1], dict(x=0, y=0, w=1, h=1))
                    self.remember_image(k)
                elif k[1] == "audio/wav":
                    require(media.describe(data, k[1])["duration_ms"] == row["duration_ms"])
                self.files[k] = True
            except (LookupError, ValueError, OSError, TimeoutExpired):
                self.files[k] = False
        return self.files[k]

    def valid(self, row, history=False, path=()):
        if not row or row["id"] in self.lib.blocked or key(row) in path:
            return False
        if not history and key(row) not in self.rows:
            return False
        k = key(row), history
        if k in self.checked:
            return self.checked[k]
        ok = self.file_ok(row)
        if "asset" in row:
            a = self.asset(row, history)
            ok = ok and self.valid(a, history)
            if ok and "start_ms" in row:
                ok = 0 <= row["start_ms"] < row["end_ms"] <= a["duration_ms"]
            if ok and "at_ms" in row and "duration_ms" in a:
                ok = 0 <= row["at_ms"] < a["duration_ms"]
            if ok and "page" in row:
                ok = 1 <= row["page"] <= a["pages"]
            if ok and "start" in row and "text" in a:
                ok = a["text"][row["start"] : row["end"]] == row["excerpt"]
        if ok:
            ok = all(
                self.valid(self.get(s, history), history, (*path, key(row)))
                for s in row.get("sources", [])
            )
        self.checked[k] = ok
        return ok

    def readable(self, row, history=False):
        if not row:
            return False
        if self.valid(row, history):
            return True
        return row.get("kind") == "expression" and row.get("author") == "child" and bool(row.get("text"))

    def excerpt_only(self, row):
        return row.get("medium") == "article" and row["id"] not in self.favs

    def text(self, row, full=False):
        if self.excerpt_only(row) and not full:
            return ""
        if "excerpt" in row:
            return row["excerpt"]
        if "text" in row:
            return row["text"]
        if row.get("mime") == "text/plain":
            return self.lib._bytes(row).decode()
        return ""

    def sources(self, row):
        yield row
        for note in self.notes[key(row)]:
            if not note.get("association") and self.valid(note):
                yield note

    def traits(self, row, full=False):
        if not self.lib.traits_enabled or not self.valid(row) or (self.excerpt_only(row) and not full):
            return []
        k = key(row)
        if k not in self.observations:
            active = self.index.visible(ref(row))
            area = row.get("region", dict(x=0, y=0, w=1, h=1))
            spoken = next((t["label"] for t in active if t["method"] == "transcription"), "")
            self.observations[k] = []
            for t in active:
                evidence = []
                for e in t["evidence"]:
                    if e.get("region", area) != area:
                        continue
                    if t["method"] == "text_rules" and "start" in e:
                        text = spoken if e.get("transcript") else self.text(row, full)
                        if not text or negated(text, e["start"]):
                            continue
                    evidence.append(e)
                if evidence:
                    self.observations[k].append(dict(t, evidence=evidence))
        return self.observations[k]

    def voices(self, row):
        return [r for r in self.sources(row) if r is not row and r.get("mime") == "audio/wav"]

    def caps(self, row, history=False, full=False):
        a = self.asset(row, history)
        if not self.valid(row, history):
            return ["read"]
        result = []
        if a.get("source") == "link":
            return ["link"]
        if medium(a) == "image":
            result = ["view", "palette"]
        elif medium(a) == "sound":
            result = ["play"]
            if (
                not history
                and "at_ms" not in row
                and any(t["method"] == "impulses" and t["value"]["values"] for t in self.traits(row))
            ):
                result.append("rhythm")
        elif self.excerpt_only(row) and not full:
            return ["link"]
        else:
            result = ["read"]
            if mode(a) == "pdf":
                result.append("view")
        if not history and self.voices(row):
            result.append("play_note")
        return result

    def usable(self, item):
        """A stale dependency invalidates just the affected result, not its neighbours."""
        hist = item.get("historical", False)
        row = self.get(item["target"], hist)
        if not self.readable(row, hist):
            return False
        if not self.valid(row, hist) and not item.get("standalone"):
            return False
        if item.get("favorite") and self.favs.get(row["id"]) != item["favorite"]:
            return False
        if (
            item.get("full_only")
            and self.excerpt_only(row)
            and not item.get("full")
            and not item.get("link_only")
        ):
            return False
        if item.get("requires") and not set(item["requires"]) <= set(
            self.caps(row, hist, item.get("full"))
        ):
            return False
        for dep in item.get("dependencies", []):
            if not self.valid(
                self.get(dep, dep.get("historical", False)),
                dep.get("historical", False) or dep.get("pinned_sources", False),
            ):
                return False
        for link in item.get("alignments", []):
            try:
                edge = self.lib._resolve(link, "alignment", editing=True)
                if not all(
                    self.valid(self.get(edge[k]))
                    for k in ("local", "external", "local_asset", "external_asset")
                ):
                    return False
            except (ValueError, LookupError):
                return False
        for t in item.get("evidence", []):
            try:
                if self.index.read(t)["state"] != "current":
                    return False
            except (ValueError, LookupError):
                return False
        return True

    def card(self, item, handle):
        hist = item.get("historical", False)
        row = self.get(item["target"], hist)
        a = self.asset(row, hist)
        full = item.get("full", False)
        preview = self.text(row, full) or a.get("title") or a.get("url") or mode(a)
        result = dict(
            handle=handle,
            target=ref(row),
            asset=ref(a),
            mode=mode(a),
            position=position(row),
            preview=preview[:120],
            favorite=row["id"] in self.favs,
            capabilities=self.caps(row, hist, full),
            historical=hist,
            processing=self.jobs.get(key(row), "unknown" if self.lib.traits_enabled else "disabled"),
            reasons=item["reasons"],
            **attribution(row),
        )
        for name in ("match", "matched_terms", "missing_terms", "relation", "kind"):
            if name in item:
                result[name] = item[name]
        for name in ("title", "location", "source", "created_at", "collected_at", "captured_at"):
            if a.get(name):
                result[name] = a[name]
        if not self.valid(row, hist):
            result["source_status"] = "unavailable"
        return result
