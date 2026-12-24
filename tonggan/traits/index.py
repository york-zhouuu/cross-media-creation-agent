"""Versioned, owner-scoped observations. P1 originals and expressions stay authoritative."""

import hashlib
import json
import re
import unicodedata

from ..records import Conflict, encode, now, ref, required

SCHEMA = """
CREATE TABLE IF NOT EXISTS trait_history (
    owner TEXT, id TEXT, version INTEGER, subject TEXT, sv INTEGER,
    family TEXT, active INTEGER, body TEXT, PRIMARY KEY(owner,id,version)
);
CREATE INDEX IF NOT EXISTS trait_target ON trait_history(owner,subject,sv,active);
CREATE TABLE IF NOT EXISTS trait_feedback (
    seq INTEGER PRIMARY KEY, owner TEXT, decision TEXT, action TEXT, body TEXT
);
CREATE INDEX IF NOT EXISTS trait_decision ON trait_feedback(owner,decision,seq);
CREATE TABLE IF NOT EXISTS trait_jobs (
    owner TEXT, target TEXT, version INTEGER, pipeline TEXT, state TEXT,
    token TEXT, lease REAL, detail TEXT, PRIMARY KEY(owner,target,version)
);
CREATE INDEX IF NOT EXISTS trait_pending ON trait_jobs(owner,state,lease);
"""
PIPELINE = "local-2"
DIMENSIONS = ("疏密", "重复", "强弱", "方向", "变化", "留白")
POSITION = ("shutter_ms", "at_ms", "start_ms", "end_ms", "region", "excerpt", "page", "start", "end", "manual")


def signature(*values):
    return hashlib.sha256(encode(values).encode()).hexdigest()


def normalize(label):
    return "".join(unicodedata.normalize("NFKC", required(label)).casefold().split())


def decision(target, label):
    return signature(ref(target), normalize(label))


def source(row, role):
    return dict(ref(row), kind=row["kind"], role=role, **{k: row[k] for k in POSITION if k in row})


def trait(
    label,
    method,
    evidence,
    *,
    dimensions=(),
    value=None,
    producer="algorithm",
    method_version="1",
    derived_from=(),
    sources=(),
):
    """Dimensions are optional comparison axes. Labels are intentionally open-ended."""
    if not evidence or any(k not in DIMENSIONS for k in dimensions):
        raise ValueError("请提供依据并使用已知维度，描述可以自由填写")
    if value is not None and not {"type", "unit", "basis"} <= value.keys():
        raise ValueError("读数缺少类型、单位或坐标基准")
    return dict(
        label=required(label).strip(),
        method=required(method),
        method_version=required(method_version),
        producer=producer,
        dimensions=list(dict.fromkeys(dimensions)),
        evidence=list(evidence),
        value=value,
        derived_from=[ref(x) for x in derived_from],
        sources=list(sources),
    )


def inputs(lib, target, current=True):
    """Expand actual, pinned P1 links. Never trust a client-provided position or owner."""
    seen, path, result = set(), set(), []

    def visit(link, role):
        key = (link["id"], link["version"])
        if key in path:
            raise ValueError("来源不能循环引用")
        if key in seen:
            return
        row = lib._resolve(link, editing=current)
        if row["kind"] not in ("asset", "span", "expression") or row.get("withdrawn"):
            raise LookupError("来源不可用")
        path.add(key)
        seen.add(key)
        result.append(source(row, role))
        if row["kind"] == "span":
            visit(row["asset"], "original")
        for other in row.get("sources", []):
            visit(ref(other), other["role"])
        path.remove(key)
        return row

    return visit(target, "subject"), result


class TraitIndex:
    def __init__(self, lib):
        self.lib, self.db, self.owner = lib, lib.db, lib.owner

    def _one(self, sql, *args):
        return self.db.execute(sql, (self.owner, *args)).fetchone()

    def transcript(self, target):
        row = self._one(
            "SELECT id,version FROM trait_history WHERE owner=? AND subject=? "
            "AND sv=? AND family='transcript' AND active=1", target["id"], target["version"],
        )
        return self.read(ref(row)) if row else None

    def feedback_for(self, target, label):
        row = self._one(
            "SELECT body FROM trait_feedback WHERE owner=? AND decision=? "
            "AND action!='add' ORDER BY seq DESC LIMIT 1",
            decision(target, label),
        )
        return json.loads(row[0]) if row else None

    def state(self, target, label):
        feedback = self.feedback_for(target, label)
        if not feedback:
            return "current"
        return {"deny": "rejected", "correct": "replaced", "dispute": "disputed"}.get(
            feedback["action"], "current"
        )

    def read(self, target, *, path=(), trace=False):
        if not self.lib.traits_enabled:
            raise LookupError("特质索引未启用")
        if (
            set(target) != {"id", "version"}
            or type(target["version"]) is not int
            or target["version"] < 1
        ):
            raise ValueError("需要特质标识和版本")
        tid = required(target["id"])
        if tid in path:
            raise ValueError("特质不能循环引用")
        row = self._one(
            "SELECT body,active FROM trait_history WHERE owner=? AND id=? AND version=?",
            tid,
            target["version"],
        )
        if not row or tid in self.lib.blocked:
            raise LookupError("特质不可用")
        doc = json.loads(row["body"])
        current = bool(row["active"])
        for link in doc["sources"]:
            original = self.lib._resolve(ref(link))
            if original.get("withdrawn"):
                raise LookupError("依据不可用")
            if original.get("sha256"):
                self.lib._bytes(original)
            if self.lib.get(link["id"])["version"] != link["version"]:
                current = False
        parents = [self.read(link, path=(*path, tid), trace=trace) for link in doc["derived_from"]]
        if any(p["state"] != "current" for p in parents):
            current = False
        state = self.state(doc["subjects"][0], doc["label"]) if current else "history"
        doc.update(state=state, visibility="searchable" if state == "current" else "history")
        if trace:
            doc["parents"] = parents
            events = self.db.execute(
                "SELECT body FROM trait_feedback WHERE owner=? AND decision=? ORDER BY seq",
                (self.owner, decision(doc["subjects"][0], doc["label"])),
            )
            doc["feedback"] = []
            for event in events:
                audit = json.loads(event[0])
                if audit.get("expression"):
                    try:
                        self.lib._resolve(audit["expression"])
                    except LookupError:
                        continue
                doc["feedback"].append(audit)
        return doc

    def publish(self, target, observations, *, family="base", stage="collection", replace=False):
        """Called inside the caller's write transaction after extraction, with a fresh version check."""
        if not self.lib.traits_enabled:
            raise ValueError("特质索引未启用")
        subject, base = inputs(self.lib, target)
        if not self.db.in_transaction:
            raise RuntimeError("发布特质需要写事务")
        selected = set()
        out = []
        for obs in observations:
            tid = "trait_" + signature(self.owner, family, decision(subject, obs["label"]))
            if tid in selected:
                raise ValueError("同一批的重复线索应先合并依据")
            selected.add(tid)
            sources = list(base)
            for link in obs["sources"]:
                _, deps = inputs(self.lib, ref(link))
                sources.extend(d for d in deps if d not in sources)
            for parent in obs["derived_from"]:
                if self.read(parent, path=(tid,))["state"] != "current":
                    raise Conflict("上游特质已变化")
            doc = dict(
                obs,
                id=tid,
                owner=self.owner,
                subjects=[source(subject, "subject")],
                sources=sources,
                scope="source",
                stage=stage,
                context=None,
                state="current",
                visibility="searchable",
            )
            last = self._one(
                "SELECT * FROM trait_history WHERE owner=? AND id=? ORDER BY version DESC LIMIT 1", tid
            )
            if last and last["active"]:
                old = json.loads(last["body"])
                if all(old[k] == v for k, v in doc.items() if k != "stage"):
                    out.append(ref(old))
                    continue
            doc.update(version=last["version"] + 1 if last else 1, created_at=now())
            self.db.execute(
                "UPDATE trait_history SET active=0 WHERE owner=? AND id=?", (self.owner, tid)
            )
            self.db.execute(
                "INSERT INTO trait_history VALUES (?,?,?,?,?,?,1,?)",
                (
                    self.owner,
                    tid,
                    doc["version"],
                    subject["id"],
                    subject["version"],
                    family,
                    encode(doc),
                ),
            )
            out.append(ref(doc))
        if replace:
            for row in self.db.execute(
                "SELECT id FROM trait_history WHERE owner=? AND subject=? "
                "AND sv=? AND family=? AND active=1",
                (self.owner, subject["id"], subject["version"], family),
            ).fetchall():
                if row["id"] not in selected:
                    self.db.execute(
                        "UPDATE trait_history SET active=0 WHERE owner=? AND id=?",
                        (self.owner, row["id"]),
                    )
        return out

    def visible(self, target=None, query=None):
        if not self.lib.traits_enabled:
            return []
        sql = "SELECT id,version,body FROM trait_history WHERE owner=? AND active=1"
        args = [self.owner]
        if target:
            self.lib._resolve(target)
            sql += " AND subject=? AND sv=?"
            args.extend((target["id"], target["version"]))
        hits = []
        needle = normalize(query) if query else None
        for row in self.db.execute(sql, args):
            if query:
                doc = json.loads(row["body"])
                if not any(needle in normalize(s) for s in (doc["label"], *doc["dimensions"])):
                    continue
            try:
                item = self.read(ref(row))
            except LookupError:
                continue
            if item["state"] == "current":
                hits.append(item)
        return sorted(hits, key=lambda t: t["producer"] != "child")


def matching_targets(lib, query, include_full_text=False):
    """Return a pinned, openable target. Maintain literal P1 matches while analysis is pending."""
    raw = required(query).strip().casefold()
    # Limit expansion to the photo prompts we can interpret reliably. Preserve literal search.
    phrase = raw.rstrip("。？！?!")
    photo = re.fullmatch(
        r"(?:帮我找(?:找|出)?|找(?:找|出)?|我想找)?(?:(?:那|一)[些张])?(?:有|带有)?"
        r"(.+?)的(?:那张)?(?:画面|照片|图片|图)", phrase,
    )
    term = (photo[1].strip() or raw) if photo else phrase or raw
    if term in ("看似静止但有移动感", "有移动感"):
        term = "移动感"
    terms = [term, "移动感"] if term == "速度感" else [term]
    hits = {}

    def excerpt_only(row):
        return (not include_full_text and row.get("medium") == "article"
                and not lib.favorite_state(row["id"])["active"])

    def include(row, preview, observation=None):
        links = [ref(s) for s in row.get("sources", []) if s["kind"] in ("asset", "span")]
        # A saved association is also an independent input for the next combination.
        if row.get("association"):
            links = [ref(row)]
        for target in links or [ref(row)]:
            try:
                found = lib._resolve(target)
                asset = lib._resolve(found["asset"]) if "asset" in found else found
                if row.get("association"):
                    inputs(lib, ref(row), current=False)
            except LookupError:
                continue
            mode = asset.get("medium")
            if found["kind"] == "expression":
                mode = "expression"
            elif not mode:
                mode = "sound" if asset.get("mime") == "audio/wav" else "record"
            if photo and mode != "image":
                continue
            key = (target["id"], target["version"])
            hit = hits.setdefault(
                key,
                dict(
                    target=target, mode=mode, title=asset.get("title"), matched=ref(row), preview=preview
                ),
            )
            if observation:
                item = dict(
                    ref(observation),
                    label=observation["label"],
                    producer=observation["producer"],
                    method=observation["method"],
                    dimensions=observation["dimensions"],
                    source=ref(row),
                    evidence=observation["evidence"],
                    derived_from=observation["derived_from"],
                )
                reasons = hit.setdefault("traits", [])
                if item not in reasons:
                    reasons.append(item)

    for kind in ("span", "asset", "expression"):
        for row in lib._current(kind):
            if row.get("withdrawn"):
                continue
            fields = ("title", "location", "url") if excerpt_only(row) else (
                "excerpt", "text", "title", "location", "url"
            )
            match = next(
                (
                    row[k]
                    for k in fields
                    if isinstance(row.get(k), str) and term in row[k].casefold()
                ),
                None,
            )
            if match:
                offset = max(0, match.casefold().index(term) - 30)
                include(row, match[offset : offset + 120])
    index = TraitIndex(lib)
    for item in (item for word in terms for item in index.visible(query=word)):
        try:
            row = lib._resolve(ref(item["subjects"][0]), editing=True)
        except (Conflict, LookupError):
            continue
        if not excerpt_only(row):
            include(row, item["label"][:120], item)
    return dict(matches=list(hits.values()))
