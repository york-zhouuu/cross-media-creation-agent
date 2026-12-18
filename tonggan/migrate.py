"""在全新目录演练 v1 副本导入。保留逐版映射，不切换当前工作库。"""
import argparse
import json
from pathlib import Path

from . import media
from .records import Library, body, encode, ref, required


def migrate(copy, destination):
    copy = Path(copy).resolve()
    destination = Path(destination).resolve()
    if destination == copy or copy in destination.parents:
        raise ValueError("请把新目录放在旧库副本以外")
    catalog = (copy / "library.json").resolve()
    if catalog.parent != copy:
        raise ValueError("索引文件超出副本目录")
    old = json.loads(catalog.read_text(encoding="utf-8"))
    if old.get("schema") != 1:
        raise ValueError("只支持旧版通感库副本")
    items = {item["id"]: item for item in old["items"]}
    if len(items) != len(old["items"]) or old["history"].keys() - items.keys():
        raise ValueError("旧标识重复或历史缺少对应原件")
    destination.mkdir(mode=0o700, exist_ok=False)
    with Library(destination) as lib, lib.db:
        lib.db.execute("BEGIN IMMEDIATE")
        lib.db.execute("CREATE TABLE legacy (id TEXT, version INTEGER, snapshot TEXT, "
                       "mapping TEXT, PRIMARY KEY(id, version))")
        importer = _Importer(copy, old, lib, items)
        for key in reversed(items):
            importer.import_item(key)
        report = {"mapping": importer.mapping, "review": importer.review,
                  "skipped_tasks": len(old.get("tasks", []))}
        lib.db.execute("CREATE TABLE migration_report (report TEXT)")
        lib.db.execute("INSERT INTO migration_report VALUES (?)", (encode(report),))
        return report


class _Importer:
    def __init__(self, copy, old, lib, items):
        self.copy, self.old, self.lib, self.items = copy, old, lib, items
        self.mapping = {}
        self.review = []

    def asset_body(self, row):
        if row["type"] == "text":
            data, mime, source = row["text"].encode(), "text/plain", "text"
        else:
            path = (self.copy / row["file"]).resolve()
            if self.copy / "media" not in path.parents:
                raise ValueError("文件超出副本的 media 目录")
            data, mime = path.read_bytes(), row["mime"]
            source = {"image": "screenshot", "music": "file"}[row["type"]]
        return dict(self.lib._file(data, mime), source=source, title=row["title"],
                    captured_at=row.get("occurred_at") or None, location=row.get("location") or None,
                    origin=row.get("origin"), sample=row.get("sample", False),
                    legacy_source=row["source"], labels=row.get("labels", []))

    def map_source(self, source):
        key = source["id"]
        self.import_item(key)
        mapped = self.mapping[key].get(str(source["version"]))
        if not mapped:
            raise ValueError(f"旧来源缺少版本或存在循环引用 {key}")
        target = mapped.get("span") or mapped.get("asset") or mapped["expression"]
        actual = self.lib.get(**target)
        for field in ("start_ms", "end_ms"):
            if field in source and source[field] != actual.get(field):
                raise ValueError(f"旧引用与原区间不符 {key}")
        return target

    def import_item(self, key):
        if key in self.mapping:
            return
        if key not in self.items:
            raise ValueError(f"找不到旧来源 {key}")
        versions = self.mapping[key] = {}
        item = self.items[key]
        history = self.old["history"].get(key, []) + [item]
        artifact = span = note = None
        for version, row in enumerate(history, 1):
            if (row["version"] != version or row["id"] != key or row["type"] != item["type"]
                    or row["created_at"] != item["created_at"]):
                raise ValueError(f"旧库版本或创建信息不一致 {key}")
            at = row["created_at"] if version == 1 else row["updated_at"]
            if row["type"] == "idea":
                sources = [self.map_source(link) for link in row["refs"]]
                links = self.lib._links(sources, row["created_at"], "original")
                entry = dict(text=required(row["text"]), author="unknown", sources=links)
                artifact = self.lib._put("expression", entry, at, artifact)
            else:
                artifact = self.lib._put("asset", self.asset_body(row), at, artifact)
                if row["type"] == "music":
                    bounds = media.position(artifact, start_ms=row["start_ms"], end_ms=row["end_ms"])
                    span = self.lib._put("span", dict(asset=ref(artifact), **bounds), at, span)
                    self.lib.content(**ref(span))
            mapped = {artifact["kind"]: ref(artifact)}
            if span:
                mapped["span"] = ref(span)
            target = span or artifact
            if row.get("note"):
                linked_at = note["created_at"] if note else at
                links = self.lib._links([ref(target)], linked_at, "original")
                entry = dict(text=row["note"], author="unknown", sources=links)
                note = self.lib._put("expression", entry, at, note)
                mapped["note"] = ref(note)
            elif note and not note.get("withdrawn"):
                note = self.lib._put("expression", dict(body(note), withdrawn=True), at, note)
            versions[str(version)] = mapped
            self.lib.db.execute("INSERT INTO legacy VALUES(?,?,?,?)",
                                (key, version, encode(row), encode(mapped)))
        if item["type"] == "idea" or note:
            self.review.append(dict(id=key, reason="旧库未指明表达作者和是否单独收藏，保留原关联"))
        if span and span["start_ms"] == 0 and span["end_ms"] == artifact["duration_ms"]:
            self.review.append(dict(id=key, reason="整段范围可能来自默认值，待核对收藏目标"))
        elif item["type"] != "idea":
            self.lib._toggle(target["id"], True, item["created_at"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy")
    parser.add_argument("destination")
    args = parser.parse_args()
    print(encode(migrate(args.copy, args.destination)))
