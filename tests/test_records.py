"""按 OpenSpec 场景名逐项验收。所有写入仅在隔离临时目录内。"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch
import wave
import zipfile

from tonggan.records import Conflict, Library, SaveFailed, ref

ROOT = Path(__file__).resolve().parents[1]
A = (ROOT / "examples/star-rhythm/beat-a.wav").read_bytes()
B = (ROOT / "examples/star-rhythm/beat-b.wav").read_bytes()


class RecordsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "library"
        self.lib = self.enterContext(Library(self.path))
        self.save = self.lib.save

    def two_spans(self):
        asset = self.save("beat", "asset", data=A, title="鼓点.wav")
        a = self.save("A", "span", asset=ref(asset), start_ms=3420, end_ms=9000)
        b = self.save("B", "span", asset=ref(asset), start_ms=1000, end_ms=4500)
        return asset, a, b

    def observations(self):
        _, a, _ = self.two_spans()
        with patch("tonggan.records.now", return_value="2026-12-16T08:00:00+00:00"):
            rain = self.save("rain", "express", text="像下雨", sources=[ref(a)])
        with patch("tonggan.records.now", return_value="2026-12-17T08:00:00+00:00"):
            run = self.save("run", "express", text="像有人在跑", sources=[ref(a)])
        return a, rain, run

    def test_shared_model(self):
        a, rain, run = self.observations()
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM originals").fetchone()[0], 1)
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM favorites").fetchone()[0], 3)
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM revisions").fetchone()[0], 5)
        for quote in (rain, run):
            self.assertEqual(quote["kind"], "expression")
            self.assertNotIn("category", quote)
            self.assertEqual(ref(quote["sources"][0]), ref(a))
            self.assertEqual(self.lib.get(**ref(quote)), quote)

    def test_01(self):
        """只收藏整份素材"""
        asset = self.save("whole", "asset", data=A)
        with Library(self.path, readonly=True) as fresh:
            self.assertEqual(fresh.content(**ref(asset)), A)
            self.assertEqual(fresh.spans(asset["id"]), [])
            self.assertEqual(fresh.expressions(asset["id"]), [])
            self.assertEqual(fresh._current("expression"), [])
            self.assertIsNone(asset["title"])

    def test_02(self):
        """收藏过往的录音"""
        yesterday = "2026-12-16T16:05:00+08:00"
        today = "2026-12-17T10:10:00+08:00"
        with patch("tonggan.records.now", return_value=today):
            old = self.save("old", "asset", source="recording", data=A,
                            captured_at=yesterday, location="阳台")
            other = self.save("unknown", "asset", source="recording", data=B)
        self.assertEqual((old["captured_at"], old["created_at"], old["location"]),
                         (yesterday, today, "阳台"))
        self.assertIsNone(other["captured_at"])
        self.assertIsNone(other["location"])
        new = self.save("later", "metadata", target=ref(other), captured_at=yesterday, location="阳台")
        self.assertEqual((new["version"], new["created_at"], new["location"]), (2, today, "阳台"))
        self.assertEqual(self.lib.get(**ref(other)), other)

    def check_audio(self, span, start, end):
        actual = self.lib.content(**ref(span))
        with wave.open(BytesIO(A)) as full, wave.open(BytesIO(actual)) as part:
            rate = full.getframerate()
            full.setpos(start * rate // 1000)
            count = end * rate // 1000 - full.tell()
            self.assertEqual(part.getframerate(), rate)
            self.assertEqual(part.getnframes(), count)
            self.assertEqual(part.readframes(count), full.readframes(count))

    def test_03(self):
        """同一首歌收藏两段"""
        original, a, b = self.two_spans()
        self.assertEqual(self.lib.spans(original["id"]), [a, b])
        self.assertNotEqual(a["id"], b["id"])
        self.assertEqual(a["asset"], b["asset"])
        self.check_audio(b, 1000, 4500)
        self.check_audio(a, 3420, 9000)
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM originals").fetchone()[0], 1)

    def test_04(self):
        """改原片段或另存"""
        original, a, b = self.two_spans()
        quote = self.save("q", "express", text="像雨", sources=[ref(a)])
        moved = self.save("adjust", "move", target=ref(a), start_ms=3600, end_ms=9000)
        self.assertEqual((moved["id"], moved["version"]), (a["id"], 2))
        self.check_audio(moved, 3600, 9000)
        self.check_audio(self.lib.get(**ref(quote["sources"][0])), 3420, 9000)
        self.assertEqual(self.lib.expressions(**ref(moved)), [])
        self.assertEqual(self.lib.expressions(**ref(a)), [quote])
        by_song = self.lib.read("spans", **ref(original))
        self.assertEqual([s["expressions"] for s in by_song], [[quote], []])
        self.assertEqual(by_song[0]["expressions"][0]["sources"][0]["position"]["start_ms"], 3420)
        self.assertEqual(self.lib.get(b["id"]), b)
        self.assertEqual(self.lib.content(original["id"]), A)
        third = self.save("new", "span", asset=ref(original), start_ms=3600, end_ms=9000)
        self.assertNotEqual(third["id"], moved["id"])
        self.assertEqual(self.lib.expressions(third["id"]), [])

    def test_05(self):
        """同名文件内容不同"""
        original, a, _ = self.two_spans()
        quote = self.save("q", "express", text="像雨", sources=[ref(a)])
        other = self.save("other", "asset", title=original["title"], data=B)
        self.assertNotEqual(original["id"], other["id"])
        self.assertEqual(self.lib.content(other["id"]), B)
        self.assertEqual(self.lib.spans(other["id"]), [])
        self.assertEqual(self.lib.expressions(other["id"]), [])
        self.assertEqual(self.lib.expressions(a["id"]), [quote])
        self.check_audio(a, 3420, 9000)

    def test_points_and_links(self):
        song = self.save("song", "asset", data=A, favorite=False)
        point = self.save("at", "span", asset=ref(song), at_ms=3420)
        self.assertNotIn("end_ms", point)
        with self.assertRaises(ValueError):
            self.lib.content(**ref(point))
        for position in (dict(at_ms=True), dict(at_ms=-1), dict(at_ms=12000),
                         dict(start_ms=1, end_ms=1), dict(start_ms=0.5, end_ms=2),
                         dict(start_ms=0, end_ms=12001), dict(at_ms=1, start_ms=0)):
            with self.assertRaises(ValueError):
                self.save("invalid", "span", asset=ref(song), **position)
        link = self.save("url", "asset", source="link", url="https://example.org/song")
        self.save("bookmark", "span", asset=ref(link), at_ms=1250)
        with self.assertRaises(ValueError):
            self.save("clip", "span", asset=ref(link), start_ms=1200, end_ms=1300)
        with self.assertRaises(LookupError):
            self.lib.content(link["id"])

    def test_06(self):
        """先有一句话，后来才有素材"""
        first = self.save("thought", "express", text="屋顶上像有一群小人在跳舞")
        self.assertEqual(first["sources"], [])
        later = self.save("sound", "asset", data=B)
        amended = self.save("link", "supplement", target=ref(first), sources=[ref(later)])
        for key in ("id", "text", "created_at", "author"):
            self.assertEqual(first[key], amended[key])
        link, = amended["sources"]
        self.assertEqual((ref(link), link["role"]), (ref(later), "supplement"))
        self.assertGreaterEqual(link["linked_at"], later["created_at"])
        self.assertEqual(self.lib.expressions(later["id"]), [amended])
        self.assertEqual(self.lib.get(**ref(first)), first)

    def test_07(self):
        """同一片段多次表达"""
        a, rain, run = self.observations()
        self.assertNotEqual(rain["id"], run["id"])
        self.assertEqual(self.lib.expressions(a["id"]), [rain, run])
        self.assertEqual([q["text"] for q in (rain, run)], ["像下雨", "像有人在跑"])
        self.assertEqual([q["author"] for q in (rain, run)], ["child", "child"])
        self.assertLess(rain["created_at"], run["created_at"])
        self.assertEqual(self.lib.get(a["id"]), a)
        self.assertEqual(self.lib.content(**a["asset"]), A)
        self.assertEqual(self.lib.expressions(a["asset"]["id"]), [])

    def test_08(self):
        """刚才说的词有误"""
        a, rain, run = self.observations()
        edited = self.save("typo", "correct", target=ref(rain), text="像小雨")
        self.assertEqual(edited, dict(rain, text="像小雨", version=2, updated_at=edited["updated_at"]))
        self.assertEqual(self.lib.get(**ref(rain)), rain)
        self.assertEqual(self.lib.expressions(a["id"]), [edited, run])

    def test_09(self):
        """新想法来自旧内容"""
        _, _, run = self.observations()
        with zipfile.ZipFile(ROOT / "docs/examples/obsidian-links.zip") as z:
            png = z.read("通感关联样例/素材/夜路.png")
        image = self.save("photo", "asset", data=png, mime="image/png")
        sources = [ref(run), ref(image)]
        idea = self.save("new", "express", text="画一个追赶雨滴的小孩", sources=sources)
        self.assertNotEqual(idea["id"], run["id"])
        self.assertEqual([ref(s) for s in idea["sources"]], sources)
        self.assertEqual([s["role"] for s in idea["sources"]], ["inspired_by", "original"])
        self.assertEqual(self.lib.get(run["id"]), run)
        self.assertEqual(self.lib.expressions(image["id"]), [idea])

    def test_10(self):
        """Codex 提出一个联想"""
        text = "让路灯也跑起来"
        before = self.lib.db.total_changes
        self.assertFalse(self.save("view", "suggestion", text=text)["saved"])
        self.assertEqual(self.lib.db.total_changes, before)
        saved = self.save("keep", "suggestion", text=text, retain=True)
        self.assertEqual((saved["author"], saved["text"]), ("codex", text))
        self.assertEqual(self.lib._current("expression"), [saved])

    def test_voice_is_an_expression(self):
        original, a, _ = self.two_spans()
        solo = self.save("say", "express", voice=B)
        voice = self.save("comment", "express", voice=B, sources=[ref(a)])
        whole = self.save("about", "express", text="整首都很有意思", sources=[ref(original)])
        self.assertEqual(self.lib.content(**ref(voice)), B)
        self.assertEqual(self.lib.content(**ref(solo)), B)
        self.assertEqual(self.lib.expressions(a["id"]), [voice])
        self.assertEqual(self.lib.expressions(**ref(original)), [whole])
        self.assertEqual(self.lib._current("asset"), [original])
        with self.assertRaises(ValueError):
            self.save("invalid", "express", text="", voice=A)

    def favorite(self, op, row, active=True):
        state = self.lib.favorite_state(row["id"])
        return self.save(op, "favorite", target=ref(row), active=active, expected=state["version"])

    def test_11(self):
        """从片段里单独收下一句话"""
        a, rain, run = self.observations()
        saved = self.favorite("star", run)
        self.assertTrue(saved["changed_at"])
        self.assertEqual(self.lib.favorites(), [run])
        self.assertEqual(self.lib.expressions(a["id"]), [rain, run])
        fixed = self.save("fix", "correct", target=ref(run), text="像有人在奔跑")
        self.assertEqual(self.lib.favorites(), [fixed])
        self.assertEqual(self.lib.expressions(a["id"]), [rain, fixed])
        self.assertEqual(self.lib.favorite_state(run["id"]), saved)

    def test_12(self):
        """取消并重新收藏"""
        a, rain, run = self.observations()
        link = self.save("idea", "express", text="画一个追赶雨滴的小孩", sources=[ref(run)])
        self.favorite("star", run)
        self.favorite("remove", run, False)
        self.assertEqual(self.lib.favorites(), [])
        self.assertEqual(self.lib.expressions(a["id"]), [rain, run])
        self.assertEqual(self.lib.expressions(run["id"]), [link])
        self.assertEqual(self.lib.get(**ref(link["sources"][0])), run)
        restored = self.favorite("again", run)
        self.assertEqual(restored, self.favorite("again2", run))
        self.assertEqual(self.lib.favorites(), [run])
        self.assertEqual(self.lib.content(**a["asset"]), A)

    def test_favorite_scope(self):
        asset = self.save("audio", "asset", data=A, favorite=False)
        point = self.save("at", "span", asset=ref(asset), at_ms=200)
        self.assertEqual(self.lib.favorites("asset"), [])
        self.assertEqual(self.lib.favorites("span"), [point])
        self.favorite("hide", point, False)
        self.assertEqual(self.lib.favorites("span"), [])
        self.assertEqual(self.lib.spans(asset["id"]), [point])
        with self.assertRaises(Conflict):
            self.save("stale", "favorite", target=ref(point), active=True, expected=1)

    def test_13(self):
        """保存超时后重试"""
        params = dict(operation="req", action="express", text="像下雨")
        with Library(self.path) as client:
            original = client.save(**params)
        self.save("edit", "correct", target=ref(original), text="像小雨")
        with Library(self.path) as fresh:
            self.assertEqual(fresh.save(**params), original)
            with self.assertRaises(Conflict):
                fresh.save("req", "express", text="另一句")
            self.assertEqual(len(fresh._current("expression")), 1)
            self.assertEqual(fresh.get(original["id"])["text"], "像小雨")
        original = self.save("sound", "asset", data=A)
        self.assertEqual(original, self.save("sound", "asset", data=A))
        with self.assertRaises(Conflict):
            self.save("sound", "asset", data=B)

    def test_14(self):
        """在不同时间重复同一句话"""
        with patch("tonggan.records.now", return_value="2026-12-16T08:00:00+00:00"):
            first = self.save("say1", "express", text="像下雨")
        with patch("tonggan.records.now", return_value="2026-12-17T08:00:00+00:00"):
            second = self.save("say2", "express", text="像下雨")
        self.assertNotEqual(first["id"], second["id"])
        self.assertLess(first["created_at"], second["created_at"])
        self.assertEqual(self.lib._current("expression"), [first, second])

    def test_17(self):
        """旧界面正在修改已变更的目标"""
        first = self.save("one", "express", text="下雨")
        with Library(self.path) as other:
            latest = other.save("two", "correct", target=ref(first), text="下大雨")
        with self.assertRaisesRegex(Conflict, "重新核对") as caught:
            self.save("three", "correct", target=ref(first), text="下小雨")
        self.assertEqual(caught.exception.current, ref(latest))
        draft = caught.exception.draft
        self.assertEqual(draft["text"], "下小雨")
        self.assertEqual(self.lib.get(first["id"]), latest)
        final = self.save(**dict(draft, target=ref(latest)))
        self.assertEqual((final["text"], final["version"]), ("下小雨", 3))
        self.assertEqual(self.lib.get(**ref(latest)), latest)

    def test_failure_after_writing_before_receipt(self):
        self.lib.db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON operations "
                            "BEGIN SELECT RAISE(ABORT, 'disk failure'); END")
        with self.assertRaises(SaveFailed) as caught:
            self.save("retry", "asset", data=A)
        with Library(self.path, readonly=True) as fresh:
            for table in ("originals", "revisions", "favorites", "operations"):
                self.assertEqual(fresh.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.lib.db.execute("DROP TRIGGER fail")
        restored = self.save(**caught.exception.draft)
        self.assertEqual(self.lib.content(**ref(restored)), A)
        self.assertEqual(self.lib.favorites("asset"), [restored])

    def test_parallel_retries(self):
        barrier = Barrier(2)

        def submit(_):
            with Library(self.path) as client:
                barrier.wait(timeout=5)
                return client.save("shared", "express", text="像雨")

        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(submit, (1, 2))
        self.assertEqual(a, b)
        self.assertEqual(self.lib._current("expression"), [a])

    def test_15(self):
        """新会话按不同意图取回"""
        a, rain, run = self.observations()
        self.favorite("keep", run)
        self.favorite("also", rain)
        self.favorite("cancel", rain, False)
        self.save("other", "express", text="另一条")
        if os.getenv("TEST_CODEX") == "1":
            command = ["node", "experiments/beat-picker/tests/records-probe.mjs",
                       str(self.path), sys.executable, a["id"]]
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)
            history, saved = json.loads(result.stdout)
        else:
            def read(**query):
                result = subprocess.run([sys.executable, "-m", "tonggan.read", str(self.path)],
                                        cwd=ROOT, input=json.dumps(query), check=True,
                                        capture_output=True, text=True)
                return json.loads(result.stdout)["records"]
            history = read(view="expressions", id=a["id"])
            saved = read(view="favorites")
        self.assertEqual([ref(r) for r in history], [ref(rain), ref(run)])
        self.assertEqual([r["text"] for r in history], ["像下雨", "像有人在跑"])
        self.assertEqual(saved, [history[1]])
        self.assertEqual(saved[0]["created_at"], run["created_at"])
        self.assertEqual(saved[0]["author"], "child")
        context = saved[0]["sources"][0]["context"]
        self.assertEqual((ref(context), context["start_ms"], context["end_ms"]), (ref(a), 3420, 9000))
        self.assertTrue(context["playable"])

    def test_16(self):
        """旧文件丢失或无权访问"""
        a, rain, _ = self.observations()
        original = self.lib.get(**a["asset"])
        self.save("move", "move", target=ref(a), start_ms=3600, end_ms=9000)
        self.save("other", "asset", data=B, title=original["title"])

        def verify(client, status):
            record, = client.read("record", **ref(rain))
            self.assertEqual(record["text"], "像下雨")
            source = record["sources"][0]["context"]
            self.assertEqual((source["start_ms"], source["end_ms"]), (3420, 9000))
            self.assertEqual(source["status"], status)
            self.assertFalse(source["playable"])
            with self.assertRaises(LookupError):
                client.content(**ref(a))
            return source

        with Library(self.path, blocked=[original["id"]]) as limited:
            self.assertNotIn("original", verify(limited, "unavailable"))
            self.assertNotIn(original, limited.favorites("asset"))
            with self.assertRaises(LookupError):
                limited.save("beat", "asset", data=A, title="鼓点.wav")
        with self.lib.db:
            self.lib.db.execute("DELETE FROM originals WHERE sha256=?", (original["sha256"],))
        verify(self.lib, "missing_or_damaged")
        with self.lib.db:
            self.lib.db.execute("DELETE FROM revisions WHERE id=? AND version=1", (a["id"],))
        missing = self.lib.read("record", **ref(rain))[0]["sources"][0]
        self.assertEqual(ref(missing), ref(a))
        self.assertEqual(missing["context"]["status"], "unavailable")
        self.assertNotIn("start_ms", missing["context"])
        self.assertEqual(missing["position"], {"start_ms": 3420, "end_ms": 9000})

    def test_other_owner(self):
        asset, a, _ = self.two_spans()
        with Library(self.path, owner="other") as other:
            self.assertEqual(other.favorites("asset"), [])
            for fn in (lambda: other.get(**ref(a)), lambda: other.content(**ref(asset)),
                       lambda: other.spans(asset["id"]), lambda: other.expressions(a["id"]),
                       lambda: other.save("msg", "express", text="?", sources=[ref(a)]),
                       lambda: other.save("toggle", "favorite", target=ref(a), active=False, expected=1)):
                with self.assertRaises(LookupError):
                    fn()
            own = other.save("beat", "asset", data=A, title="鼓点.wav")
            self.assertNotEqual(own["id"], asset["id"])
            with self.assertRaises(LookupError):
                self.lib.get(own["id"])

    def test_first_span_is_one_action(self):
        bounds = dict(start_ms=3420, end_ms=9000)
        with self.assertRaises(ValueError):
            self.save("first", "capture", data=A, position=dict(start_ms=9000, end_ms=3420))
        self.assertEqual(self.lib._current("asset"), [])
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM originals").fetchone()[0], 0)
        saved = self.save("first", "capture", data=A, position=bounds)
        self.assertEqual(self.save("first", "capture", data=A, position=bounds), saved)
        self.assertEqual(self.lib.favorites("asset"), [])
        self.assertEqual(self.lib.favorites("span"), [saved])
        self.check_audio(saved, 3420, 9000)
        self.assertEqual(self.lib.content(**saved["asset"]), A)

    def test_damaged_file_and_readonly(self):
        for data in (b"", b"noise", A[:-100]):
            with self.assertRaises(ValueError):
                self.save("asset", "asset", data=data)
        with Library(self.path, readonly=True) as reader:
            with self.assertRaises(SaveFailed):
                reader.save("denied", "express", text="测试")
        self.assertEqual(self.lib.db.execute("SELECT count(*) FROM operations").fetchone()[0], 0)
