"""通感本地记录。一个操作在同一事务中保存原件、版本、收藏和回执。"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

from . import media


def parse_timestamp(value):
    """Validate phone UTC and hand-entered times without modifying the original record."""
    stamp = required(value)
    return datetime.fromisoformat(stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def ref(record):
    return {"id": record["id"], "version": record["version"]}


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def required(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("缺少有效标识或内容")
    return value


class SaveFailed(RuntimeError):
    """本地写入未能确认。调用方保留 draft，可原样重试。"""


class Conflict(ValueError):
    def __init__(self, message, current=None):
        super().__init__(message)
        self.current = current


_SCHEMA = """
CREATE TABLE IF NOT EXISTS revisions (
    seq INTEGER PRIMARY KEY, owner TEXT, id TEXT, version INTEGER,
    kind TEXT, created_at TEXT, updated_at TEXT, body TEXT,
    UNIQUE (owner, id, version)
);
CREATE VIEW IF NOT EXISTS current_records AS
    SELECT r.* FROM revisions r WHERE NOT EXISTS (
        SELECT 1 FROM revisions n
        WHERE n.owner=r.owner AND n.id=r.id AND n.version>r.version
    );
CREATE TABLE IF NOT EXISTS originals (
    owner TEXT, sha256 TEXT, data BLOB, PRIMARY KEY(owner, sha256)
);
CREATE TABLE IF NOT EXISTS favorites (
    owner TEXT, target TEXT, version INTEGER, active INTEGER, changed_at TEXT,
    PRIMARY KEY(owner, target)
);
CREATE TABLE IF NOT EXISTS operations (
    owner TEXT, operation TEXT, fingerprint TEXT, result TEXT,
    PRIMARY KEY(owner, operation)
);
"""


def body(record):
    return {k: v for k, v in record.items()
            if k not in ("id", "version", "kind", "created_at", "updated_at")}


def unpack(row):
    return {**json.loads(row["body"]), **{key: row[key] for key in
            ("id", "version", "kind", "created_at", "updated_at")}}


class Library:
    """owner 由本机宿主绑定。工具调用方不能通过参数切换身份或库。"""

    def __init__(self, root, *, owner="local", readonly=False, blocked=(), traits_enabled=None):
        self.blocked = frozenset(blocked)
        self.owner = required(owner)
        root = Path(root).expanduser().resolve()
        self.root = root
        self.traits_enabled = (os.getenv("TONGGAN_TRAITS","1") != "0"
                               if traits_enabled is None else traits_enabled)
        path = root / "records.sqlite3"
        if not readonly:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not path.exists():
                path.touch(mode=0o600, exist_ok=True)
        mode = "ro" if readonly else "rw"
        self.db = sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)
        self.db.row_factory = sqlite3.Row
        if not readonly:
            self.db.executescript(_SCHEMA)
            if self.traits_enabled:
                from .traits.index import SCHEMA
                self.db.executescript(SCHEMA)
        elif not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='trait_history'").fetchone():
            self.traits_enabled = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def _put(self, kind, body, at, previous=None):
        key = previous["id"] if previous else kind + "_" + uuid4().hex
        version = previous["version"] + 1 if previous else 1
        created = previous["created_at"] if previous else at
        self.db.execute("INSERT INTO revisions VALUES(NULL,?,?,?,?,?,?,?)",
                        (self.owner, key, version, kind, created, at, encode(body)))
        if self.traits_enabled and kind in ("asset","span","expression") and not body.get("withdrawn"):
            from .traits.index import PIPELINE
            self.db.execute("INSERT OR IGNORE INTO trait_jobs VALUES (?,?,?,?,'pending',NULL,NULL,NULL)",
                            (self.owner,key,version,PIPELINE))
        return dict(body, id=key, version=version, kind=kind, created_at=created, updated_at=at)

    def get(self, id, version=None):
        if version is not None and (type(version) is not int or version < 1):
            raise ValueError("版本应为正整数")
        row = self.db.execute(
            "SELECT * FROM revisions WHERE owner=? AND id=? AND (? IS NULL OR version=?) "
            "ORDER BY version DESC LIMIT 1", (self.owner, required(id), version, version)).fetchone()
        if row is None or id in self.blocked:
            raise LookupError("记录或指定版本不可用，请核对标识或权限")
        record = unpack(row)
        if not self._accessible(record):
            raise LookupError("原始依据不可用")
        return record

    def _accessible(self, record):
        # A retained system association depends on its inputs. Independently authored
        # words remain readable when the original sound or image is no longer accessible.
        if record["id"] in self.blocked:
            return False
        if record.get("author") != "codex" or not record.get("association"):
            return True
        stack = list(record["sources"])
        seen = set()
        while stack:
            entry = stack.pop()
            key = (entry["id"], entry["version"])
            if key in seen:
                continue
            seen.add(key)
            row = self.db.execute("SELECT body FROM revisions WHERE owner=? AND id=? AND version=?",
                                  (self.owner, *key)).fetchone()
            if not row or key[0] in self.blocked:
                return False
            data = json.loads(row[0])
            if data.get("withdrawn"):
                return False
            if "asset" in data:
                stack.append(data["asset"])
            stack.extend(data.get("sources", []))
        return True

    def _resolve(self, target, kind=None, *, editing=False):
        if (not isinstance(target, dict) or set(target) != {"id", "version"}
                or target["version"] is None):
            raise ValueError("请使用明确的记录标识和版本")
        row = self.get(**target)
        if kind and row["kind"] != kind:
            raise ValueError("操作与目标种类不符")
        if editing:
            latest = self.get(target["id"])
            if row["version"] != latest["version"]:
                raise Conflict("内容已更改，请保留输入并重新核对当前版本", ref(latest))
        return row

    def _file(self, data, mime):
        info = media.describe(data, mime)
        self.db.execute("INSERT OR IGNORE INTO originals VALUES(?,?,?)",
                        (self.owner, info["sha256"], data))
        self._bytes(info)
        return info

    def _bytes(self, info):
        row = self.db.execute("SELECT data FROM originals WHERE owner=? AND sha256=?",
                              (self.owner, info["sha256"])).fetchone()
        if not row or media.digest(row[0]) != info["sha256"]:
            raise LookupError("原件缺失或内容已损坏")
        return row[0]

    def _asset(self, at, *, data=None, mime="audio/wav", source="file", title=None,
               captured_at=None, location=None, url=None, favorite=True):
        body = dict(source=source, title=title, captured_at=captured_at, location=location)
        if type(favorite) is not bool:
            raise ValueError("请明确是否收藏整份素材")
        if source == "recording" and mime != "audio/wav":
            raise ValueError("录音原件需要可读的声音文件")
        if captured_at:
            parse_timestamp(captured_at)
        if source == "link":
            parsed = urlsplit(required(url))
            if data is not None or parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError("需要有效的外部出处")
            body["url"] = url
        elif source in ("file", "recording", "text", "screenshot") and url is None:
            body.update(self._file(data, mime))
        else:
            raise ValueError("请核对素材来源")
        row = self._put("asset", body, at)
        if favorite:
            self._toggle(row["id"], True, at)
        return row

    def _capture(self, at, *, position, **original):
        """首次只收片段时，把未单独收藏的原件和范围放在一个事务里。"""
        asset = self._asset(at, favorite=False, **original)
        return self._span(at, asset=ref(asset), **position)

    def _span(self, at, *, asset, **position):
        original = self._resolve(asset, "asset")
        body = dict(asset=asset, **media.position(original, **position))
        row = self._put("span", body, at)
        self._toggle(row["id"], True, at)
        return row

    def _metadata(self, at, *, target, **changes):
        original = self._resolve(target, "asset", editing=True)
        if not changes or changes.keys() - {"title", "captured_at", "location"}:
            raise ValueError("只能补充标题、采集时间或地点")
        if changes.get("captured_at"):
            parse_timestamp(changes["captured_at"])
        return self._put("asset", {**body(original), **changes}, at, original)

    def _move(self, at, *, target, **position):
        old = self._resolve(target, "span", editing=True)
        asset = self._resolve(old["asset"], "asset")
        new = dict(asset=ref(asset), **media.position(asset, **position))
        return self._put("span", new, at, old)

    def _links(self, sources, at, role):
        links = []
        for target in sources:
            record = self._resolve(target)
            if any(ref(link) == target for link in links):
                raise ValueError("来源重复")
            relation = "inspired_by" if role == "original" and record["kind"] == "expression" else role
            link = dict(target, kind=record["kind"], role=relation, linked_at=at)
            if record["kind"] == "span":
                # 版本不可用时，仍可从有权读取的原话找回当时的定位。
                keys = ("at_ms", "start_ms", "end_ms", "region", "page", "excerpt", "start", "end")
                link["position"] = {k: record[k] for k in keys if k in record}
            links.append(link)
        return links

    def _message(self, text, voice):
        if (text is None) == (voice is None):
            raise ValueError("每次保存一条文字或语音")
        return dict(text=required(text)) if voice is None else self._file(voice, "audio/wav")

    def _express(self, at, *, text=None, voice=None, sources=()):
        return self._put("expression", dict(self._message(text, voice), author="child",
                         sources=self._links(sources, at, "original")), at)

    def _suggestion(self, at, *, text, retain=False, sources=()):
        if retain is not True:
            raise ValueError("只有明确保留的建议才可写入")
        return self._put("expression", dict(text=required(text), author="codex",
                         sources=self._links(sources, at, "original")), at)

    def _supplement(self, at, *, target, sources):
        old = self._resolve(target, "expression", editing=True)
        seen = {link["id"] for link in old["sources"]} | {old["id"]}
        links = self._links(sources, at, "supplement")
        if not links or any(link["id"] in seen for link in links):
            raise ValueError("请补充不同的来源")
        return self._put("expression", dict(body(old), sources=old["sources"] + links), at, old)

    def _correct(self, at, *, target, text=None, voice=None):
        old = self._resolve(target, "expression", editing=True)
        content = dict(self._message(text, voice), author=old["author"], sources=old["sources"])
        if old.get("association"):
            content["association"] = dict(old["association"], rewritten_by="child")
            content["author"] = "child"
        return self._put("expression", content, at, old)

    def favorite_state(self, id):
        self.get(id)
        old = self.db.execute("SELECT * FROM favorites WHERE owner=? AND target=?",
                              (self.owner, id)).fetchone()
        return dict(target=id, active=bool(old and old["active"]),
                    version=old["version"] if old else 0, changed_at=old["changed_at"] if old else None)

    def _toggle(self, key, active, at, expected=0):
        old = self.favorite_state(key)
        if type(active) is not bool or type(expected) is not int:
            raise ValueError("请明确收藏动作和当前收藏版本")
        if old["version"] != expected:
            raise Conflict("收藏状态已变化，请重新核对", old)
        if old["active"] == active:
            return old
        self.db.execute("INSERT OR REPLACE INTO favorites VALUES(?,?,?,?,?)",
                        (self.owner, key, expected + 1, active, at))
        return dict(target=key, active=active, version=expected + 1, changed_at=at)

    def _favorite(self, at, *, target, active, expected):
        self._resolve(target, editing=True)
        return self._toggle(target["id"], active, at, expected)

    def favorites(self, kind="expression"):
        rows = self.db.execute(
            "SELECT r.* FROM favorites f JOIN current_records r "
            "ON r.owner=f.owner AND r.id=f.target "
            "WHERE f.owner=? AND f.active=1 AND r.kind=? ORDER BY f.changed_at, r.seq",
            (self.owner, kind))
        return [r for r in map(unpack, rows) if self._accessible(r)]

    def save(self, operation, action, *, checks=(), **inputs):
        """调用方在首次提交前生成 operation，超时重试时复用。"""
        required(operation)
        try:
            return self._save(operation, action, inputs, checks)
        except Conflict as error:
            error.draft = dict(operation=operation, action=action, checks=checks, **inputs)
            raise
        except sqlite3.Error as error:
            failure = SaveFailed("无法确认保存结果，请检查存储后用同一操作重试")
            failure.draft = dict(operation=operation, action=action, checks=checks, **inputs)
            raise failure from error

    def _save(self, operation, action, inputs, checks):
        from .capture import collect
        from functools import partial
        actions = {"bundle": partial(collect, self), "asset": self._asset, "metadata": self._metadata, "span": self._span,
                   "move": self._move, "express": self._express, "suggestion": self._suggestion,
                   "supplement": self._supplement, "correct": self._correct,
                   "favorite": self._favorite, "capture": self._capture}
        if action == "suggestion" and inputs.get("retain", False) is False:
            return dict(text=required(inputs.get("text")), author="codex", saved=False)
        if action not in actions:
            raise ValueError("未知保存动作")
        fingerprint = media.digest(encode([action, {
            k: ["bytes", media.digest(v)] if isinstance(v, bytes) else ["json", v]
            for k, v in inputs.items()
        }]).encode())
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            receipt = self.db.execute("SELECT * FROM operations WHERE owner=? AND operation=?",
                                      (self.owner, operation)).fetchone()
            if receipt:
                if receipt["fingerprint"] != fingerprint:
                    raise Conflict("这次操作已经保存了其他内容，请核对提交")
                result = json.loads(receipt["result"])
                if result.get("id", result.get("target")) in self.blocked:
                    raise LookupError("保存结果不可访问")
                return result
            # 在同一写事务中核对打开操作页时的版本，成功重试依旧返回原回执。
            for target in checks:
                self._resolve(target, editing=True)
            result = actions[action](now(), **inputs)
            self.db.execute("INSERT INTO operations VALUES(?,?,?,?)",
                            (self.owner, operation, fingerprint, encode(result)))
        return result

    def content(self, id, version=None):
        """原件与口述原样返回。时间点是定位标记，没有独立音轨。"""
        row = self.get(id, version)
        if row["kind"] == "span":
            if "region" in row or "excerpt" in row:
                return self.content(**row["asset"])
            if "at_ms" in row:
                raise ValueError("时间点没有独立音轨，请从原件定位")
            return media.clip(self.content(**row["asset"]), row["start_ms"], row["end_ms"])
        if "sha256" not in row:
            raise LookupError("此记录没有本地文件")
        return self._bytes(row)

    def _current(self, kind):
        rows = self.db.execute(
            "SELECT r.* FROM current_records r LEFT JOIN revisions first "
            "ON first.owner=r.owner AND first.id=r.id AND first.version=1 "
            "WHERE r.owner=? AND r.kind=? ORDER BY julianday(r.created_at), coalesce(first.seq, r.seq)",
            (self.owner, kind))
        return [r for r in map(unpack, rows) if self._accessible(r)]

    def spans(self, id, version=None):
        if self.get(id, version)["kind"] != "asset":
            raise ValueError("请指定原件")
        return [row for row in self._current("span") if row["asset"]["id"] == id
                and (version is None or row["asset"]["version"] == version)]

    def expressions(self, id, version=None):
        self.get(id, version)
        return [row for row in self._current("expression")
                if not row.get("withdrawn") and any(
                    s["id"] == id and (version is None or s["version"] == version)
                    for s in row["sources"])]

    def _availability(self, row):
        if row.get("source") == "link":
            return dict(status="link_only", playable=False)
        if "sha256" not in row:
            return dict(status="text", playable=False)
        try:
            self._bytes(row)
        except LookupError:
            return dict(status="missing_or_damaged", playable=False)
        return dict(status="available", playable=row["mime"] == "audio/wav")

    def _describe(self, row, *, include_sources=True):
        """只展开一层表达来源。片段始终按保存的版本还原原件。"""
        if row["kind"] == "span":
            try:
                asset = self._resolve(row["asset"], "asset")
            except LookupError:
                return dict(row, status="unavailable", playable=False)
            return dict(row, original=asset, **self._availability(asset))
        result = dict(row, **self._availability(row))
        if include_sources and row["kind"] == "expression":
            result["sources"] = []
            for source in row["sources"]:
                try:
                    target = self._resolve(ref(source))
                    context = self._describe(target, include_sources=False)
                except LookupError:
                    context = dict(status="unavailable", playable=False)
                result["sources"].append(dict(source, context=context))
        return result

    def read(self, view, *, id=None, version=None, kind="expression"):
        """以一致快照返回 Codex 所需的记录、来源状态及当前收藏版本。"""
        with self.db:
            self.db.execute("BEGIN")
            if view == "favorites":
                if id is not None or version is not None or kind not in ("asset", "span", "expression"):
                    raise ValueError("请按目标种类查询独立收藏")
                rows = self.favorites(kind)
            elif view == "record":
                rows = [self.get(id, version)]
            elif view == "expressions":
                rows = self.expressions(id, version)
            elif view == "spans":
                rows = self.spans(id, version)
            else:
                raise ValueError("未知查询")
            from .capture import details
            result = [dict(self._describe(row), favorite=self.favorite_state(row["id"])) for row in rows]
            for item in result:
                if item["status"] != "unavailable":
                    item.update(details(self, item))
            if view == "spans":
                by_id = {span["id"]: span for span in result}
                for span in result:
                    span["expressions"] = []
                for quote in self._current("expression"):
                    if quote.get("withdrawn"):
                        continue
                    for key in dict.fromkeys(s["id"] for s in quote["sources"]):
                        if key in by_id:
                            by_id[key]["expressions"].append(quote)
            return result
