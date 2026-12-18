"""Single-user local catalog. Files are immutable, writes are locked and atomic."""
import base64
import binascii
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import wave
import zipfile

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT = Path.home() / ".tonggan" / "library"
spec = importlib.util.spec_from_file_location(
    "tonggan_rhythm", PROJECT / ".agents/skills/tonggan-create/scripts/rhythm.py")
rhythm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rhythm)
MEDIA = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "audio/wav": "wav"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def uid(prefix):
    return prefix + "_" + secrets.token_hex(8)


def need(test, message):
    if not test:
        raise ValueError(message)


def field(value, limit=200, required=False):
    need(isinstance(value, str) and len(value) <= limit, f"请填写 {limit} 字以内的内容")
    v = value.strip()
    need(v or not required, "请补充必要的内容")
    return v


def find(rows, key):
    row = next((r for r in rows if r["id"] == key), None)
    need(row, "没有这条记录，请刷新后再选")
    return row


def item_at(data, key, version=None):
    row = find(data["items"], key)
    if version is None or row["version"] == version:
        return row
    entry = next((v for v in data["history"].get(key, []) if v["version"] == version), None)
    need(entry, "找不到当时的版本，未替换为当前版本")
    return entry


def ref(row):
    return {k: row[k] for k in ("id", "version", "start_ms", "end_ms") if k in row}


def signal(row):
    """Traceable rules only. No remote inference or open-ended model tags."""
    out = {}
    def add(key, reason):
        if key:
            out.setdefault(key, reason)
    for k, v in (("title", "标题"), ("text", "原句"), ("note", "点评"), ("location", "地点")):
        for bit in re.split(r"\W+", row.get(k, "")):
            add(bit[:24], v)
    for label in row.get("labels", []):
        add(label, "手动标签")
    if row.get("colors"):
        add("可取色", "图片色样")
    if row.get("analysis"):
        add("鼓点", "选段内有分离的声响")
        series = row["analysis"]["onsets_ms_in_clip"]
        gaps = [b-a for a, b in zip(series, series[1:])]
        if len(gaps) >= 2:
            if all(x > y for x, y in zip(gaps, gaps[1:])):
                add("先疏后密", "相邻声响的间隔逐次缩短")
            if all(x < y for x, y in zip(gaps, gaps[1:])):
                add("先密后疏", "相邻声响的间隔逐次变长")
    return [{"tag": k, "basis": v} for k, v in out.items()]


def search(data, query="", kind="", location="", date="", axis="created_at"):
    need(axis in {"created_at", "occurred_at"}, "请选择入库时间或发生时间")
    query = query.strip().casefold()
    matches = []
    for row in data["items"]:
        if kind and row["type"] != kind:
            continue
        if location and location.casefold() not in row.get("location", "").casefold():
            continue
        if date:
            val = row.get(axis, "")
            if axis == "created_at":
                val = datetime.fromisoformat(val).astimezone().date().isoformat()
            if not val.startswith(date):
                continue
        fields = [("标题", row["title"]), ("点评", row.get("note", "")), ("原句", row.get("text", "")),
                  ("地点", row.get("location", "")), ("来源", row.get("origin", ""))]
        fields.extend((t["basis"], t["tag"]) for t in row.get("tags", []))
        hits = list(dict.fromkeys(f"{label} · {v[:40]}" for label, v in fields if query and query in v.casefold()))
        if not query or hits:
            matches.append(dict(row, hits=hits[:3]))
    return matches


class Store:
    def __init__(self, root=DEFAULT):
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.catalog = self.root / "library.json"
        (self.root / "media").mkdir(exist_ok=True, mode=0o700)

    @contextmanager
    def transaction(self, write=False):
        with (self.root / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            db = {"schema": 1, "items": [], "history": {}, "tasks": []}
            if self.catalog.exists():
                db = json.loads(self.catalog.read_text(encoding="utf8"))
                need(db.get("schema") == 1, "不是通感工作库，请另选空目录")
            yield db
            if write:
                with tempfile.NamedTemporaryFile("w", dir=self.root, encoding="utf8", delete=False) as tmp:
                    json.dump(db, tmp, ensure_ascii=False, indent=2)
                    tmp.flush()
                    os.fsync(tmp.fileno())
                os.replace(tmp.name, self.catalog)

    def read(self):
        with self.transaction() as db:
            return db

    def file(self, row):
        path = (self.root / row["file"]).resolve()
        need(self.root / "media" in path.parents and path.is_file(), "原文件不可用，请核对本地库")
        return path

    def create(self, entry, payload=None, demo=False):
        kind = entry["type"]
        need(kind in ("image", "music", "text"), "请选择画面、声音或文字")
        row = {"id": uid("insp"), "version": 1, "type": kind,
               "title": field(entry["title"], 80, True), "note": field(entry.get("note", ""), 600),
               "created_at": now(), "location": field(entry.get("location", ""), 80),
               "occurred_at": field(entry.get("occurred_at", ""), 40),
               "origin": field(entry.get("origin", ""), 320), "sample": demo}
        if row["occurred_at"]:
            datetime.fromisoformat(row["occurred_at"])
        labels = entry.get("labels", [])
        need(isinstance(labels, list), "标签格式有误")
        row["labels"] = list(dict.fromkeys(field(t, 24) for t in labels if t))
        if kind == "text":
            row.update(source="write_text", text=field(entry["text"], 4000, True))
        else:
            if payload is None:
                try:
                    payload = base64.b64decode(entry["payload"], validate=True)
                except (binascii.Error, TypeError) as err:
                    raise ValueError("文件读取失败") from err
            mime = entry["mime"]
            need(mime in MEDIA, "需要 PNG、JPEG、WebP 或 WAV")
            if kind == "image":
                valid = {"image/png":payload.startswith(b"\x89PNG\r\n\x1a\n"),
                         "image/jpeg":payload.startswith(b"\xff\xd8\xff"),
                         "image/webp":payload[:4]==b"RIFF" and payload[8:12]==b"WEBP"}
                need(valid.get(mime), "图片格式不符")
                colors = entry.get("colors", [])
                need(isinstance(colors, list) and all(re.fullmatch("#[0-9a-fA-F]{6}", c) for c in colors), "颜色格式错误")
                row.update(source="online_screenshot", colors=colors[:8])
            else:
                need(mime == "audio/wav", "音频请使用 WAV")
                import io
                with wave.open(io.BytesIO(payload), "rb") as wav:
                    duration = wav.getnframes() * 1000 // wav.getframerate()
                    need(wav.getsampwidth()==2 and wav.getnchannels() in (1,2), "需要 16 位 PCM WAV")
                start, end = entry.get("start_ms", 0), entry.get("end_ms", duration)
                need(type(start) is int and type(end) is int and 0 <= start < end <= duration, "选段超出声音范围")
                row.update(source="local_audio", start_ms=start, end_ms=end, duration_ms=duration)
            row.update(mime=mime, file=f"media/{row['id']}.{MEDIA[mime]}")
            path = self.root / row["file"]
            with path.open("xb") as stream:
                stream.write(payload)
            try:
                if kind=="music":
                    times = rhythm.impulses(path, row["start_ms"], row["end_ms"])
                    if times:
                        row["analysis"]={"onsets_ms_in_clip":times}
            except Exception:
                path.unlink(missing_ok=True)
                raise
        row["tags"] = signal(row)
        with self.transaction(True) as db:
            db["items"].insert(0, row)
        return row

    def edit(self, key, version, note, labels):
        with self.transaction(True) as db:
            row = find(db["items"], key)
            need(row["version"] == version, "这条灵感已更新，刷新后再编辑")
            need(isinstance(labels,list), "标签格式有误")
            db["history"].setdefault(key, []).append(dict(row))
            row.update(note=field(note,600),labels=list(dict.fromkeys(field(v,24) for v in labels if v)),
                       version=version+1,updated_at=now())
            row["tags"] = signal(row)
        return row

    def idea(self, text, sources):
        text = field(text,600,True)
        with self.transaction(True) as db:
            need(isinstance(sources,list) and len(set(sources)) == len(sources) >= 2, "请至少选两件不同素材")
            refs = [ref(find(db["items"], k)) for k in sources]
            row = dict(id=uid("idea"), version=1, type="idea",source="association",
                       title=text[:40],text=text,refs=refs,created_at=now(),note="",labels=[])
            row["tags"] = signal(row)
            db["items"].insert(0, row)
            return row

    def seed(self):
        need(not self.read()["items"], "仅空库可初始化合成示例")
        samples = PROJECT / "examples/star-rhythm"
        with zipfile.ZipFile(PROJECT / "docs/examples/obsidian-links.zip") as z:
            night = z.read("通感关联样例/素材/夜路.png")
        # The two files are synthetic, from the same examples as the skill.
        self.create(dict(type="music", title="慢慢散开的鼓点", note="越往后，两下之间等得越久。",
                         mime="audio/wav", start_ms=1000, end_ms=9000, origin="鼓点乙"), (samples/"beat-b.wav").read_bytes(),True)
        self.create(dict(type="text", title="雨夜", text="雨点像在给夜路打拍子。",note="想把声音画在窗上。"),demo=True)
        self.create(dict(type="music",title="最后几下挨得很近",note="像一串追上来的脚步。",mime="audio/wav",
                         start_ms=1000,end_ms=9000,origin="鼓点甲"), (samples/"beat-a.wav").read_bytes(),True)
        self.create(dict(type="image",title="蓝紫色的夜路",note="快天黑了，月亮还很亮。",mime="image/png",
                         colors=["#141d40","#3e4269","#886ea6","#fff2c5"],labels=["夜景","蓝紫色"]),night,True)
