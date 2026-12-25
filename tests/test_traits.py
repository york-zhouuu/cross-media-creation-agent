"""P2 acceptance. Numbering follows inspiration-traits, then contextual-associations."""

import base64
import io
import struct
import tempfile
import unittest
import wave
import zlib
from pathlib import Path
from unittest.mock import patch

from tonggan.capture import Capture
from tonggan.mobile import receive
from tonggan.records import Conflict, Library, ref
from tonggan.sound import SoundSession
from tonggan.traits.extract import extract
from tonggan.traits.index import trait
from tonggan.traits.session import TraitSession

ROOT = Path(__file__).resolve().parents[1]
A, B = [(ROOT / f"examples/star-rhythm/beat-{i}.wav").read_bytes() for i in ("a", "b")]
BOX = dict(x=0.1, y=0.25, w=0.1, h=0.5)


def fixture_png(*, reverse=False, marker=None):
    """100 x 40, each row has three bright regions at unequal intervals."""

    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    pixels = b"".join(
        b"\xff\xff\x00" if 10 <= x < 20 or 60 <= x < 70 or 85 <= x < 95 else b"\x00\x00\xff"
        for x in (reversed(range(100)) if reverse else range(100))
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 100, 40, 8, 2, 0, 0, 0))
        + (chunk(b"tEXt", b"fixture\0" + str(marker).encode()) if marker is not None else b"")
        + chunk(b"IDAT", zlib.compress((b"\0" + pixels) * 40))
        + chunk(b"IEND", b"")
    )


def b64(data):
    return base64.b64encode(data).decode()


class Examples(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lib = self.enterContext(Library(self.root))
        self.sound = SoundSession(self.lib)
        self.capture = Capture(self.lib)
        self.s = TraitSession(self.lib, sound=self.sound)
        self.idx = self.s.index

    def song(self, key="A", data=A):
        return ref(
            self.lib.save(
                key, "capture", data=data, title=key, position={"start_ms": 1000, "end_ms": 9000}
            )
        )

    def image(self):
        return self.lib.save(
            "image",
            "bundle",
            mode="image",
            payload={"data": b64(fixture_png()), "mime": "image/png", "regions": [BOX], "title": "车窗"},
        )

    def say(self, op, text, to=None):
        return ref(self.lib.save(op, "express", text=text, sources=[to] if to else []))

    def item(self, target, label):
        candidates = self.idx.visible(target)
        self.assertIn(label, [r["label"] for r in candidates], self.idx.status(target))
        return next(i for i in candidates if i["label"] == label)

    def search(self, word):
        return self.capture.search(word)["matches"]

    def suggest(self, t, label):
        return self.s.produce(t, "suggest", authorized=True, interpretation=label)

    def mix(self):
        return self.s.mix([ref(self.image()), self.song()], style="imagine", suggestion="路灯也在赶车")


class TraitAcceptance(Examples):
    def test_01(self):
        """新说法没有预设分类"""
        x = self.say("phrase", "像玻璃打了个哈欠")
        self.idx.drain()
        self.assertEqual(self.item(x, "玻璃打了个哈欠")["dimensions"], [])
        self.assertEqual(self.search("玻璃打了个哈欠")[0]["target"], x)
        self.assertEqual(self.lib.get(**x)["text"], "像玻璃打了个哈欠")

    def test_02(self):
        """同一维度用于不同媒介"""
        audio = self.song()
        image = self.image()["asset"]
        self.s.observe(audio)
        self.s.observe(image, intent="赶时间")
        a = self.item(audio, "先疏后密")
        b = self.item(image, "亮区横向间距")
        self.assertIn("疏密", a["dimensions"])
        self.assertIn("疏密", b["dimensions"])
        self.assertEqual([r["value"]["unit"] for r in (a, b)], ["ms", "width_ratio"])
        self.assertEqual(b["value"]["values"], [0.5, 0.25])
        self.assertEqual({m["target"]["id"] for m in self.search("疏密")}, {audio["id"], image["id"]})

    def test_03(self):
        """追踪一条派生结论"""
        target = self.song()
        self.idx.drain()
        parent = self.item(target, "先疏后密")
        with self.lib.db:
            self.lib.db.execute("BEGIN IMMEDIATE")
            (derived,) = self.idx.publish(
                target,
                [trait("间隔缩短", "trend", [{"input": ref(parent)}], derived_from=[parent])],
                family="test",
            )
        trace = self.s.explain(derived)
        self.assertEqual(ref(trace["parents"][0]), ref(parent))
        self.assertEqual(trace["parents"][0]["sources"][0]["start_ms"], 1000)
        self.assertEqual(trace["parents"][0]["sources"][1]["kind"], "asset")
        with self.assertRaisesRegex(ValueError, "循环"), self.lib.db:
            self.lib.db.execute("BEGIN IMMEDIATE")
            self.idx.publish(target, [trait("先疏后密", "loop", [{}], derived_from=[derived])])
        other = self.enterContext(Library(self.root, owner="other"))
        with self.assertRaises(LookupError):
            TraitSession(other).explain(derived)

    def test_04(self):
        """手机先离线收下"""
        entry = dict(
            schema=1, mode="text", collectedAt="2026-12-16T08:00:00Z", payload={"text": "光往后跑"}
        )
        self.assertFalse(self.idx.claim())
        target = receive(self.lib, "a" * 32, "b" * 32, entry)
        self.assertEqual(self.idx.status(target)["state"], "pending")
        self.assertEqual(self.capture.recent_mobile()[0]["target"], target)
        self.assertEqual(self.search("光往后跑")[0]["target"], target)
        self.idx.drain()
        self.assertEqual(self.search("移动感")[0]["target"], target)

    def test_05(self):
        """同一批内容重复投递"""
        target = self.song()
        self.assertEqual(self.song(), target)
        self.idx.drain()
        before = self.idx.visible(target)
        with Library(self.root) as other:
            actual = TraitSession(other).produce(target)["traits"]
            self.assertEqual(before, actual)
        self.assertEqual(len(self.lib.favorites("span")), 1)
        self.assertEqual(len(self.lib._current("expression")), 0)
        self.assertEqual(len(self.s.inspect(target, True)["versions"]), len(before))

    def test_06(self):
        """分析服务不可用"""
        q = self.say("q", "听见雨")
        v = ref(self.lib.save("voice", "express", voice=B))
        seen = []

        def adapter(task, payload):
            seen.append(task)
            if task == "interpret":
                return dict(version="fake-local-v1", text="急促")
            self.assertEqual(base64.b64decode(payload["wav_base64"]), B)
            return dict(version="fake-asr-v1", text="像有人在跑")

        s = TraitSession(self.lib, provider=adapter)
        self.assertEqual(s.produce(v, "transcribe")["state"], "denied")
        self.assertEqual(s.produce(q, "interpret")["state"], "denied")
        self.assertFalse(seen)
        with patch.dict("os.environ", {"TONGGAN_LOCAL_TRAIT_PROVIDER": ""}), patch("tonggan.traits.offline.PYTHON", self.root / "missing"):
            missing = TraitSession(self.lib)
            self.assertEqual(missing.produce(v, "transcribe", True)["state"], "unavailable")
            self.assertEqual(missing.produce(q, "interpret", True)["state"], "unavailable")
        self.assertEqual(self.lib.content(**v), B)
        self.assertEqual(self.search("听见雨")[0]["target"], q)
        self.assertEqual(s.produce(q, "interpret", True)["state"], "candidate")
        self.assertFalse(self.search("急促"))
        root = s.produce(v, "transcribe", True)["transcript"]
        self.assertEqual(s.explain(root)["producer"], "model")
        self.assertEqual(s.explain(ref(self.item(v, "奔跑")))["parents"][0]["method"], "transcription")
        self.assertNotIn("text", self.lib.get(**v))

    def test_07(self):
        """两段等长的鼓点"""
        a, b = self.song(), self.song("B", B)
        self.idx.drain()
        for t, label, gaps in [
            (a, "先疏后密", [3000, 2000, 1500, 700, 500]),
            (b, "先密后疏", [500, 700, 1500, 2000, 3000]),
        ]:
            row = self.item(t, label)
            self.assertEqual(row["value"]["values"], gaps)
            self.assertEqual(len(row["evidence"][0]["onsets_ms_in_clip"]), 6)
            self.assertIn(t, [m["target"] for m in self.search(label)])
            self.assertEqual(self.item(t, "时长")["value"]["amount"], 8000)

    def test_08(self):
        """圈选局部和整图不一致"""
        image = self.image()
        self.idx.drain()
        area = self.item(ref(image), "黄色")
        self.assertEqual(area["value"]["values"][0]["hex"], "#FFFF00")
        self.assertEqual(area["value"]["values"][0]["share"], 1.0)
        self.assertEqual(self.item(image["asset"], "蓝色")["value"]["values"][0]["share"], 0.7)
        self.assertEqual(area["evidence"][0]["region"], BOX)
        self.assertIn(ref(image), [v["target"] for v in self.search("黄色")])

    def test_09(self):
        """文字与个人感受的作者不同"""
        p = dict(
            text="窗外的光往后跑",
            url="https://mp.weixin.qq.com/s/demo",
            marks=[dict(start=0, end=7, excerpt="窗外的光往后跑")],
            note="我想起了回家",
        )
        saved = self.lib.save("a", "bundle", mode="article", payload=p)
        pdf = self.lib.save(
            "b",
            "bundle",
            mode="pdf",
            payload={
                "data": b64((ROOT / "docs/inspiration-library-architecture.pdf").read_bytes()),
                "marks": [dict(page=3, manual=True, excerpt="蓝窗")],
            },
        )
        self.idx.drain()
        self.assertEqual(self.item(ref(saved), "移动感")["evidence"][0]["author"], "external")
        self.assertEqual(self.item(saved["notes"][0], "我想起了回家")["evidence"][0]["author"], "child")
        clue = self.item(ref(pdf), "蓝窗")["evidence"][0]
        self.assertTrue(clue["manual"])
        self.assertEqual(clue["page"], 3)

    def test_10(self):
        """没有可用的音轨或节拍"""
        link = ref(self.lib.save("link", "asset", source="link", url="https://example.org/song"))
        mark = ref(self.lib.save("point", "span", asset=link, at_ms=38000))
        self.say("comment", "像雨", mark)
        self.idx.drain()
        self.assertFalse(self.idx.visible(mark))
        self.assertEqual(self.search("像雨")[0]["target"], mark)
        self.assertEqual(self.s.observe(mark, manual="closer")["preview"]["spacing"]["basis"], "manual")
        for key, data in [("silent", bytes(32000)), ("dense", b"\x00\x40" * 16000)]:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wav:
                wav.setparams((1, 2, 8000, 16000, "NONE", ""))
                wav.writeframes(data)
            sound = ref(self.lib.save(key, "asset", data=buf.getvalue()))
            result = self.s.observe(sound)
            self.assertIsNone(result["preview"]["spacing"])
            self.assertIn("没有可靠", result["job"]["detail"])

    def test_11(self):
        """同一片段在两天引发不同表达"""
        a = self.song()
        with patch("tonggan.records.now", return_value="2026-12-16T08:00:00Z"):
            one = self.say("q1", "像下雨", a)
        with patch("tonggan.records.now", return_value="2026-12-17T08:00:00Z"):
            two = self.say("q2", "像有人在跑", a)
        self.idx.drain()
        self.assertEqual([ref(i) for i in self.lib.expressions(**a)], [one, two])
        for q, label in [(one, "下雨"), (two, "奔跑")]:
            self.assertEqual(self.item(q, label)["sources"][1]["id"], a["id"])
        self.assertFalse(self.search("紧张"))
        self.assertFalse(self.search("追赶"))

    def test_12(self):
        """使用原文没有的词找回素材"""
        target = ref(self.image())
        note = self.say("q", "车一开，窗上的光往后跑", target)
        self.assertEqual(self.search("往后跑")[0]["target"], target)
        self.assertFalse(self.search("移动感"))
        self.idx.drain()
        (hit,) = self.search("移动感")
        self.assertEqual(hit["target"], target)
        self.assertEqual(hit["traits"][0]["source"], note)
        self.assertEqual(hit["traits"][0]["evidence"][0]["quote"], "往后跑")

    def test_13(self):
        """修改系统的解读"""
        target = ref(self.image())
        old = self.suggest(target, "孤独")
        event = self.s.feedback("op", ref(old), "correct", "它在安静地等人")
        self.assertEqual(self.item(target, event["explanation"])["producer"], "child")
        self.assertFalse(self.search("孤独"))
        self.assertEqual(self.search("等人")[0]["target"], target)
        audit = self.s.inspect(target, True)["feedback"][0]
        self.assertEqual((audit["producer"], audit["label"], audit["actor"]), ("codex", "孤独", "child"))
        self.assertFalse(self.lib.favorites())

    def test_14(self):
        """否定以后再次生产"""
        a = self.say("a", "窗外的光往后跑")
        b = self.say("b", "轻轻地流动")
        self.idx.drain()
        old = self.item(a, "移动感")
        self.s.feedback("no", ref(old), "deny")
        self.s.produce(a)
        self.assertEqual(self.suggest(a, "移动感")["state"], "suppressed")
        self.assertEqual(self.s.explain(ref(old))["state"], "rejected")
        self.assertEqual([m["target"] for m in self.search("移动感")], [b])
        self.assertFalse(self.s.inspect(b, True)["feedback"])

    def test_15(self):
        """补充另一种说法"""
        song = self.song()
        note = self.say("old", "像雨", song)
        self.idx.drain()
        before = self.lib.get(**note)
        new = self.s.feedback("add", ref(self.item(note, "像雨")), "add", "还像发光的雨滴")
        self.assertEqual(self.lib.get(**note), before)
        self.assertNotEqual(new["expression"], note)
        self.assertEqual(self.lib.get(**new["expression"])["author"], "child")
        self.assertEqual(self.item(note, "像雨")["state"], "current")

    def test_16(self):
        """对测量结果有疑问"""
        song = self.song()
        self.idx.drain()
        measured = self.item(song, "先疏后密")
        self.s.feedback("five", ref(measured), "dispute", "我只听到五下")
        checked = self.s.explain(ref(measured))
        self.assertEqual(checked["state"], "disputed")
        self.assertEqual(checked["value"], measured["value"])
        self.assertIsNone(self.s.observe(song)["preview"]["spacing"])
        self.assertEqual(checked["feedback"][0]["explanation"], "我只听到五下")

    def test_17(self):
        """旧任务晚于新任务返回"""
        a = self.song()
        self.s.produce(a)
        before = self.item(a, "先疏后密")
        quote = self.say("q", "光往后跑", a)
        pending = self.idx.claim(quote)
        late = extract(self.lib, quote)
        new = self.lib.save("fix", "correct", target=quote, text="安静的窗")
        self.s.produce(ref(new))
        self.assertEqual(self.idx.finish(pending, **late), "stale")
        self.assertFalse(self.search("移动感"))
        self.lib.save("unstar", "favorite", target=a, active=False, expected=1)
        self.assertEqual(before, self.item(a, "先疏后密"))

    def test_18(self):
        """原范围已变化或不可访问"""
        song = self.song()
        old = self.s.produce(song)["traits"]
        saved = self.say("q", "波浪", song)
        self.idx.drain()
        source = self.lib.get(**song)["asset"]
        changed = self.lib.save("edit", "move", target=song, start_ms=3420, end_ms=9000)
        self.idx.drain()
        self.assertEqual(
            self.item(ref(changed), "先疏后密")["evidence"][0]["onsets_ms_in_clip"],
            [580, 2580, 4080, 4780, 5280],
        )
        for r in old:
            self.assertEqual(self.s.explain(ref(r))["state"], "history")
        with Library(self.root, blocked=[source["id"]]) as limited:
            s = TraitSession(limited)
            with self.assertRaises(LookupError):
                s.explain(ref(old[0]))
            self.assertFalse(s.index.visible(ref(changed)))
            self.assertEqual(limited.get(**saved)["text"], "波浪")

    def test_19(self):
        """带着不同主题回到同一张图"""
        target = self.image()["asset"]
        a = self.s.observe(target, "赶时间")
        b = self.s.observe(target, "安静地等人")
        self.assertNotEqual(a["context"]["question"], b["context"]["question"])
        self.assertFalse(self.search("赶时间"))
        self.assertFalse(self.search("安静地等人"))
        self.assertEqual(a["traits"], b["traits"])

    def test_20(self):
        """交叉时发现了可以独立测量的颜色"""
        photo = self.image()["asset"]
        local = self.s.observe(photo, region=BOX)
        color = next(r for r in local["traits"] if r["label"] == "黄色")
        self.assertEqual(color["value"]["values"][0]["share"], 1)
        self.s.mix([photo, self.song()], style="transfer")
        with Library(self.root) as fresh:
            new = TraitSession(fresh)
            new.mix([photo, self.song("B", B)], style="imagine")
            self.assertEqual(new.explain(ref(color))["evidence"][0]["region"], BOX)
            self.assertEqual(new.observe(photo, region=BOX)["traits"], local["traits"])

    def test_21(self):
        """临时取用未收藏的素材"""
        page = self.sound.open("create", "beat-a")
        ticket = {k: page[k] for k in ("request_id", "selection_id")}
        self.sound.confirm(**ticket, source=page["source"], action="use", start_ms=3420, end_ms=9000)
        view = self.s.observe(temporary=ticket)
        self.assertEqual(len(view["spacing"]["centers"]), 5)
        self.sound.close(**ticket)
        with self.assertRaises(ValueError):
            self.s.observe(temporary=ticket)
        self.assertEqual(self.lib.db.total_changes, 0)
        self.assertFalse(self.idx.visible())

    def test_22(self):
        """两件素材都没有特质"""
        targets = [ref(self.image()), self.song()]
        pair = self.s.mix(targets)
        self.assertEqual(pair["targets"], targets)
        self.assertIsNone(pair["hint"])
        self.assertTrue(pair["contributions"][1]["playable"])
        self.assertFalse(self.idx.visible())
        self.s.dismiss(pair["mix_id"])
        self.assertFalse(self.lib.favorites())

    def test_23(self):
        """想试相反的感觉"""
        targets = [self.song(), ref(self.image())]
        suggestion = self.s.mix(targets, style="contrast")
        self.assertIn("先疏后密", suggestion["hint"])
        self.assertEqual([i["target"] for i in suggestion["contributions"]], targets)
        self.assertEqual(suggestion["scope"], "session")
        unrelated = [self.say("a", "棉花"), self.say("b", "企鹅")]
        self.assertIsNone(self.s.mix(unrelated, style="similar")["hint"])

    def test_24(self):
        """固定照片改换鼓点"""
        image = ref(self.image())
        a = self.s.mix([image, self.song()], style="transfer")
        b = self.song("B", B)
        with self.assertRaises(ValueError):
            self.s.mix([b, self.say("q", "新句")], previous=a["mix_id"], locked=[image])
        new = self.s.mix([image, b], previous=a["mix_id"], locked=[image], style="transfer")
        self.assertIn("先疏后密", a["hint"])
        self.assertIn("先密后疏", new["hint"])
        self.assertEqual(a["contributions"][0], new["contributions"][0])
        with self.assertRaises(LookupError):
            self.s.keep(a["mix_id"], "old", True)

    def test_25(self):
        """只看了一条提议"""
        mix = self.mix()
        with self.assertRaises(ValueError):
            self.s.keep(mix["mix_id"], "no", False)
        self.s.dismiss(mix["mix_id"])
        self.assertEqual(self.lib.favorites(), [])
        self.assertFalse(self.search("赶车"))
        with Library(self.root) as fresh:
            self.assertFalse(Capture(fresh).search("赶车")["matches"])
            self.assertFalse(fresh._current("expression"))

    def test_26(self):
        """收下系统联想"""
        mix = self.mix()
        args = (mix["mix_id"], "yes", True)
        result = self.s.keep(*args)
        self.assertEqual(self.s.keep(*args), result)
        with self.assertRaises(Conflict):
            self.s.keep(*args, text="换一句")
        (saved,) = self.lib.favorites()
        self.assertEqual(saved["author"], "codex")
        self.assertEqual(saved["text"], mix["hint"])
        self.assertEqual([ref(s) for s in saved["sources"]], mix["targets"])
        for t in mix["targets"]:
            self.assertEqual(self.lib.expressions(**t), [saved])
        self.assertEqual(self.lib.favorite_state(saved["id"])["active"], True)

    def test_27(self):
        """孩子改写后再交叉"""
        mix = self.mix()
        kept = self.s.keep(mix["mix_id"], "rewrite", True, "最后一盏灯没赶上车")
        quote = self.lib.get(**kept["record"])
        self.assertEqual(quote["author"], "child")
        self.assertEqual(quote["association"]["proposed_by"], "codex")
        self.assertEqual(quote["association"]["rewritten_by"], "child")
        another = self.say("d", "一朵云停下来")
        with Library(self.root) as fresh:
            s = TraitSession(fresh)
            crossed = s.mix([ref(quote), another], style="imagine")
            self.assertIn("最后一盏灯", crossed["hint"])
            self.assertEqual([ref(x) for x in fresh.get(**ref(quote))["sources"]], mix["targets"])
            self.assertFalse(Capture(fresh).search("路灯也在赶车")["matches"])

    def test_28(self):
        """从提议进入预览"""
        a = self.song()
        plan = self.s.observe(a)["preview"]
        self.assertEqual(len(plan["spacing"]["centers"]), 6)
        self.assertFalse(plan["writes_artwork"])
        item = next(v for v in plan["measurements"] if v["method"] == "impulses")
        self.assertEqual(item["value"]["unit"], "ms")
        self.assertEqual(ref(item["sources"][0]), a)
        manual = self.s.observe(a, manual="apart")["preview"]
        self.assertEqual(manual["spacing"]["basis"], "manual")
        self.assertFalse(self.lib.favorites())
        self.assertFalse(self.lib._current("work"))


class PhotoVoiceTests(Examples):
    def photo(self, consent=True, key="photo"):
        payload = dict(source="camera", captured_at="2026-12-01T08:01:01.200Z",
                       regions=[BOX], mime="image/png", data=b64(fixture_png()), voice=b64(A),
                       shutter_ms=541, transcribe=consent)
        return self.lib.save(key, "bundle", mode="image", payload=payload)

    def test_only_this_recording_is_authorized(self):
        photo = self.photo(False)
        (voice,) = photo["notes"]
        with patch("tonggan.traits.offline.transcribe") as asr:
            self.idx.drain()
            self.idx.enqueue()
            self.idx.drain()
            asr.assert_not_called()
        self.assertEqual(self.idx.status(voice)["state"], "unavailable")
        self.assertFalse(self.idx.visible(voice))
        view = self.capture.open("image", ref(photo))
        self.assertIn("未授权", view["notes"][0]["transcription"]["detail"])
        with self.assertRaises(ValueError):
            self.capture.action(view["request_id"], "retry_transcript", {"target":voice})
        with self.assertRaises(ValueError):
            self.photo("true", "bad")
        self.assertEqual(self.lib.content(**voice), A)

    def test_voice_anchors_features_correction_and_backfill(self):
        photo = self.photo()
        voice = photo["notes"][0]
        result = dict(text="车一开，窗上的光往后跑", version="fixed-test")
        with patch("tonggan.traits.offline.transcribe", return_value=result) as asr:
            self.idx.drain()
            asr.assert_called_once_with(A)
        self.assertEqual(self.lib.get(**voice)["shutter_ms"], 541)
        self.assertNotIn("text", self.lib.get(**voice))
        for word in ["往后跑","窗上的光","向后","奔跑","移动感","有移动感的画面",
                     "有移动感的照片","找那张有移动感的照片","找一张有移动感的图","看似静止但有移动感","速度感"]:
            self.assertEqual([m["target"] for m in self.search(word)], [ref(photo)], word)
        tag = self.item(voice, "移动感")
        self.assertEqual(tag["dimensions"], ["变化"])
        (evidence,) = tag["evidence"]
        self.assertEqual(evidence["quote"], "往后跑")
        self.assertEqual(result["text"][evidence["start"]:evidence["end"]], "往后跑")
        self.assertTrue(evidence["transcript"])
        (root,) = self.s.explain(ref(tag))["parents"]
        self.assertEqual(root["producer"], "model")
        self.assertEqual(root["evidence"][0]["source"], voice)
        self.assertEqual(root["sources"][0]["shutter_ms"], 541)
        self.assertEqual(root["sources"][1]["region"], BOX)
        self.assertEqual(ref(root["sources"][2]), photo["asset"])
        self.assertEqual(self.search("移动感")[0]["traits"][0]["derived_from"], [ref(root)])
        revised = "灯真的没有在移动，像玻璃打了个哈欠"
        event = self.s.feedback("correct", ref(root), "correct", revised)
        self.assertEqual(event, self.s.feedback("correct", ref(root), "correct", revised))
        self.assertEqual(self.s.explain(ref(tag))["state"], "history")
        self.assertFalse(self.search("移动感"))
        self.assertFalse(self.search("往后跑"))
        self.assertEqual(self.search("玻璃打了个哈欠")[0]["target"], ref(photo))
        with patch("tonggan.traits.offline.transcribe") as asr:
            self.idx.ensure(voice, force=True)
            asr.assert_not_called()
        info = self.capture.open("image", ref(photo))["notes"][0]["transcription"]
        self.assertEqual((info["producer"], info["text"]), ("child", revised))
        self.assertEqual(self.lib.content(**voice), A)
        self.assertEqual(len(self.lib._current("expression")), 1)
        self.say("other", "光往后跑")
        self.idx.drain()
        self.assertFalse(self.search("有移动感的照片"))

    def test_restore_previous_words_and_protect_personal_correction(self):
        photo = self.photo()
        voice = photo["notes"][0]
        original = "窗上的光往后跑"
        with patch("tonggan.traits.offline.transcribe", return_value=dict(text=original,version="fixture")):
            self.idx.drain()
        root = self.idx.transcript(voice)
        changed = self.s.feedback("adjust", ref(root), "correct", "灯没有在移动")
        self.assertFalse(self.search("有移动感的照片"))
        self.s.feedback("restore", changed["transcript"], "correct", original)
        self.assertEqual(self.search("有移动感的照片")[0]["target"], ref(photo))
        with patch("tonggan.traits.offline.transcribe") as asr:
            self.assertEqual(self.s.produce(voice, "transcribe", True)["state"], "denied")
            asr.assert_not_called()

    def test_missing_model_retry_and_stale_publication(self):
        photo = self.photo()
        voice = photo["notes"][0]
        with patch("tonggan.traits.offline.PYTHON", self.root / "missing"):
            self.idx.drain()
        page = self.capture.open("image", ref(photo))
        self.assertIn("安装", page["notes"][0]["transcription"]["detail"])
        self.assertEqual(self.lib.content(**voice), A)
        self.capture.action(page["request_id"], "retry_transcript", dict(target=voice))
        lost = self.idx.claim(voice)
        self.idx.enqueue(voice, force=True)
        text = dict(text="窗上的光往后跑", version="fixed-test")
        self.assertEqual(self.idx.finish(lost, [], transcript=text), "stale")
        with patch("tonggan.traits.offline.transcribe", return_value=text):
            self.idx.drain()
        self.assertEqual(self.search("移动感")[0]["target"], ref(photo))
        self.idx.enqueue(voice, force=True)
        active = self.idx.claim(voice)
        self.lib.save("replace", "correct", target=voice, voice=B)
        self.assertEqual(self.idx.finish(active, [], transcript=text), "stale")
        with patch("tonggan.traits.offline.transcribe") as asr:
            self.idx.drain()
            asr.assert_not_called()
        self.assertFalse(self.search("移动感"))

    def test_denied_transcript_does_not_return_after_backfill(self):
        photo = self.photo()
        voice = photo["notes"][0]
        with patch("tonggan.traits.offline.transcribe",
                   return_value=dict(text="车一开，窗上的光往后跑",version="fixed-test")):
            self.idx.drain()
        self.s.feedback("deny", ref(self.idx.transcript(voice)), "deny")
        self.idx.ensure(voice, force=True)
        self.assertFalse(self.search("移动感"))
        self.assertFalse(self.search("车一开"))
        self.assertNotIn("text", self.capture.transcription(voice))

    def test_merge_normalized_evidence_and_preserve_other_tags(self):
        for i, (text, label, expected) in enumerate([
            ("Blue BLUE，光往后跑", "Blue", {"Blue", "BLUE"}),
            ("“光 点”和“光点”", "光点", {"光 点", "光点"}),
            ("“ＢＬＵＥ”和“blue”", "ＢＬＵＥ", {"ＢＬＵＥ", "blue"}),
        ]):
            target = self.say(str(i), text)
            self.idx.drain()
            item = self.item(target, label)
            self.assertEqual({x["quote"] for x in item["evidence"]}, expected)
            for word in expected:
                self.assertIn(ref(item), [ref(t) for t in self.idx.visible(target, query=word)])
            self.idx.ensure(target, force=True)
            self.assertEqual(ref(self.item(target, label)), ref(item))
        self.assertEqual(len(self.search("移动感")), 1)

    def test_negations_stop_at_clause_boundaries(self):
        for text in ["灯真的没有在移动","不像在往后跑","不是在往后跑","没有在奔跑"]:
            note = self.say(text, text)
            self.idx.drain()
            labels = {x["label"] for x in self.idx.visible(note)}
            self.assertFalse(labels & {"向后","奔跑","移动感"})
        note = self.say("contrast","灯没有在移动，但是窗上的光往后跑")
        self.idx.drain()
        self.assertEqual(self.item(note, "移动感")["evidence"][0]["quote"], "往后跑")

    def test_phone_and_handwritten_time_formats(self):
        for i, stamp in enumerate(("2026-11-30T14:00:02.010Z","2026-11-30T22:00:02+08:00","2026-11-30T22:00")):
            for mode in ("image","sound"):
                p = (dict(source="camera",data=b64(fixture_png()),mime="image/png") if mode=="image"
                     else dict(source="recording",data=b64(A)))
                p["captured_at"] = stamp
                entry = dict(schema=1,mode=mode,collectedAt="2026-11-30T14:01:00Z",payload=p)
                key = ("%032x" % (i * 2 + int(mode == "image")))
                target = receive(self.lib, "a"*32, key, entry)
                self.assertEqual(self.lib.get(**target)["captured_at"], stamp)
                self.assertEqual(target, receive(self.lib, "a"*32, key, entry))


class OperationalTests(Examples):
    def test_scenario_inventory(self):
        spec = ROOT / "openspec/changes/produce-inspiration-traits/specs"
        if not spec.exists():
            spec = next((ROOT / "openspec/changes/archive").glob("*-produce-inspiration-traits/specs"))
        expected = [
            line.split(": ", 1)[1]
            for name in ("inspiration-traits", "contextual-associations")
            for line in (spec / name / "spec.md").read_text().splitlines()
            if line.startswith("#### Scenario: ")
        ]
        actual = [
            getattr(TraitAcceptance, name).__doc__
            for name in sorted(vars(TraitAcceptance))
            if name.startswith("test_")
        ]
        self.assertEqual(len(expected), 28)
        self.assertEqual(actual, expected)

    def test_legacy_backfill_and_feature_switch(self):
        root = self.root / "older"
        with Library(root, traits_enabled=False) as old:
            old_item = ref(old.save("old", "express", text="窗上的光往后跑"))
            self.assertFalse(Capture(old).search("移动感")["matches"])
        with Library(root, readonly=True) as view:
            self.assertTrue(Capture(view).search("窗上")["matches"])
        with Library(root) as enabled:
            jobs = TraitSession(enabled).index
            self.assertEqual(jobs.enqueue(), 1)
            self.assertEqual(jobs.drain(), {"ready": 1})
            self.assertEqual(jobs.enqueue(), 0)
            self.assertEqual(Capture(enabled).search("移动感")["matches"][0]["target"], old_item)
        with Library(root, traits_enabled=False) as off:
            self.assertFalse(Capture(off).search("移动感")["matches"])
            self.assertTrue(Capture(off).search("窗上")["matches"])
            self.assertEqual(off.get(**old_item)["text"], "窗上的光往后跑")

    def test_worker_interruption_and_failed_retry(self):
        note = self.say("quote", "又一盏路灯")
        lost = self.idx.claim(note)
        with self.lib.db:
            self.lib.db.execute("UPDATE trait_jobs SET lease=0")
        with Library(self.root) as restart:
            worker = TraitSession(restart).index
            with patch("tonggan.traits.extract.extract", side_effect=RuntimeError("no data in logs")):
                self.assertEqual(worker.drain(), {"failed": 1})
            self.assertNotIn("no data", worker.status(note)["detail"])
            self.assertEqual(worker.enqueue(note), 1)
            worker.drain()
        self.assertEqual(self.idx.finish(lost, []), "stale")
        self.assertTrue(self.idx.visible(note))
        self.assertEqual(len(self.lib._current("expression")), 1)

    def test_revoked_inputs_hide_derived_records(self):
        combo = self.mix()
        kept = self.s.keep(combo["mix_id"], "keep", True)["record"]
        self.idx.drain()
        hidden = self.lib.get(**combo["targets"][0])["asset"]["id"]
        derived = self.idx.visible(kept)
        self.assertTrue(derived)
        with Library(self.root, blocked=[hidden]) as limited:
            s = TraitSession(limited)
            with self.assertRaises(LookupError):
                s.explain(ref(derived[0]))
            self.assertFalse(limited.favorites())
            with self.assertRaises(LookupError):
                limited.read("record", **kept)
            self.assertFalse(Capture(limited).search("路灯也在赶车")["matches"])

    def test_method_change_keeps_history_and_suppression(self):
        target = self.say("key", "往后跑")
        self.idx.drain()
        old = self.item(target, "移动感")
        self.s.feedback("no", ref(old), "deny")
        obs = trait("移动感", "another_engine", [{"quote": "往后跑"}], method_version="2")
        with self.lib.db:
            self.lib.db.execute("BEGIN IMMEDIATE")
            (new,) = self.idx.publish(target, [obs])
        self.assertEqual(new["id"], old["id"])
        self.assertEqual(new["version"], 2)
        self.assertEqual(self.s.explain(ref(old))["state"], "history")
        self.assertEqual(self.s.explain(new)["state"], "rejected")
        self.assertFalse(self.search("移动感"))

    def test_multiple_inputs_and_expiry(self):
        a, b, c = (self.say(str(i), s) for i, s in enumerate(["小溪", "车站", "蓝窗"]))
        together = self.s.mix([a, b, c])
        self.assertEqual(len(together["contributions"]), 3)
        with patch("tonggan.traits.session.time.monotonic", return_value=10**12):
            with self.assertRaises(LookupError):
                self.s.keep(together["mix_id"], "late", True, text="蓝窗里的小溪")
        self.assertEqual(self.lib.favorites(), [])
