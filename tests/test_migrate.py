"""只迁移临时旧库副本。确保历史、原件和回退路径可复查。"""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tonggan.migrate import migrate
from tonggan.records import Library, ref
from tonggan.store import Store


def hashes(path):
    return {p.relative_to(path): sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file()}


class MigrationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.store = Store(root / "original")
        self.store.seed()
        image, audio, text, _ = self.store.read()["items"]
        self.audio = audio
        self.idea = self.store.idea("让脚步跑进夜路", [audio["id"], image["id"]])
        self.edited = self.store.edit(audio["id"], 1, "像有人追上来", ["步子"])
        self.cleared = self.store.edit(text["id"], 1, "", [])
        self.copy = root / "copy"
        self.new = root / "new"
        shutil.copytree(self.store.root, self.copy)
        (self.copy / "selection.json").write_text('{"selection_id":"temp-not-a-favorite"}')
        self.snapshot = hashes(self.copy)

    def test_copy_preserves_every_version(self):
        before = self.store.read()
        report = migrate(self.copy, self.new)
        self.assertEqual(hashes(self.copy), self.snapshot)
        self.assertEqual(self.store.read(), before)
        self.assertEqual(len(report["mapping"]), 5)
        self.assertEqual(len(report["review"]), 5)
        with Library(self.new, readonly=True) as lib:
            self.assertEqual(json.loads(lib.db.execute("SELECT report FROM migration_report").fetchone()[0]), report)
            self.assertEqual(len(lib._current("asset")), 4)
            self.assertEqual(len(lib._current("span")), 2)
            self.assertEqual(lib.favorites(), [])
            self.assertEqual(len(lib.favorites("span")), 2)
            self.assertNotIn("temp-not-a-favorite", json.dumps(report))
            for item in before["items"]:
                key = item["id"]
                versions = before["history"].get(key, []) + [item]
                for row in versions:
                    mapping = report["mapping"][key][str(row["version"])]
                    saved, = lib.db.execute("SELECT snapshot FROM legacy WHERE id=? AND version=?",
                                            (key, row["version"])).fetchone()
                    self.assertEqual(json.loads(saved), row)
                    if "asset" in mapping:
                        asset = lib.get(**mapping["asset"])
                        self.assertEqual(asset["created_at"], row["created_at"])
                        data = self.store.file(row).read_bytes() if "file" in row else row["text"].encode()
                        self.assertEqual(lib.content(**mapping["asset"]), data)
                    if "span" in mapping:
                        span = lib.get(**mapping["span"])
                        self.assertEqual(span["asset"], mapping["asset"])
                        self.assertEqual((span["start_ms"], span["end_ms"]),
                                         (row["start_ms"], row["end_ms"]))
                    if row["note"]:
                        note = lib.get(**mapping["note"])
                        self.assertEqual(note["text"], row["note"])
                        self.assertEqual(note["updated_at"], row.get("updated_at", row["created_at"]))
                        self.assertEqual(note["author"], "unknown")
                        self.assertEqual(ref(note["sources"][0]), mapping.get("span", mapping["asset"]))
            versions = report["mapping"][self.audio["id"]]
            self.assertEqual(versions["1"]["note"]["id"], versions["2"]["note"]["id"])
            latest, = lib.expressions(**versions["2"]["span"])
            self.assertEqual(latest["created_at"], self.audio["created_at"])
            self.assertEqual(latest["text"], self.edited["note"])
            idea = lib.get(**report["mapping"][self.idea["id"]]["1"]["expression"])
            self.assertEqual(idea["text"], self.idea["text"])
            self.assertEqual(ref(idea["sources"][0]), versions["1"]["span"])
            self.assertEqual(lib.expressions(**versions["1"]["span"]), [idea])
            self.assertCountEqual(lib.expressions(versions["2"]["span"]["id"]), [latest, idea])
            text = report["mapping"][self.cleared["id"]]
            self.assertEqual(lib.expressions(text["2"]["asset"]["id"]), [])
            self.assertTrue(lib.get(**text["1"]["note"])["text"])
        with self.assertRaises(FileExistsError):
            migrate(self.copy, self.new)

    def test_bad_reference_rolls_back(self):
        catalog = self.copy / "library.json"
        old = json.loads(catalog.read_text())
        old["items"][0]["refs"][0]["version"] = 99
        catalog.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError, "缺少版本"):
            migrate(self.copy, self.new)
        with Library(self.new, readonly=True) as lib:
            for table in ("revisions", "originals", "favorites"):
                self.assertEqual(lib.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(self.store.read()["items"][0], self.idea)

    def test_no_out_of_tree_source(self):
        file = self.copy / self.audio["file"]
        file.unlink()
        file.symlink_to(self.store.file(self.audio))
        with self.assertRaisesRegex(ValueError, "超出副本"):
            migrate(self.copy, self.new)
        with self.assertRaises(ValueError):
            migrate(self.copy, self.copy / "bad")

    def test_default_full_span_is_not_an_explicit_favorite(self):
        audio = self.store.file(self.audio).read_bytes()
        old = Store(self.copy).create(dict(type="music", mime="audio/wav", title="未选择范围"), audio)
        report = migrate(self.copy, self.new)
        self.assertTrue(any(r["id"] == old["id"] and "默认" in r["reason"] for r in report["review"]))
        pair = report["mapping"][old["id"]]["1"]
        with Library(self.new, readonly=True) as lib:
            self.assertFalse(lib.favorite_state(pair["span"]["id"])["active"])
            self.assertFalse(lib.favorite_state(pair["asset"]["id"])["active"])
            self.assertEqual(lib.content(**pair["asset"]), audio)
