"""P3 acceptance cases run against real P1/P2 storage, with a frozen clock and isolated owner."""

import base64
from datetime import datetime
from itertools import count
import json
from unittest.mock import patch

from test_traits import Examples, A, B, BOX, b64, fixture_png, ROOT
from tonggan.discovery.catalog import snapshot
from tonggan.discovery.session import Discovery
from tonggan.mobile import receive
from tonggan.records import ref, Library
from tonggan.traits.observe import prompt

NOW = datetime.fromisoformat("2026-12-23T12:00:00+08:00")
ASK = "上周在展厅拍的、有移动感的窗户"
OTHER = dict(x=0.8, y=0.1, w=0.15, h=0.3)


def targets(p):
    return [g["target"] for g in p["groups"]]


class Cases(Examples):
    def setUp(self):
        super().setUp()
        self.ids = count()
        self.d = Discovery(self.lib, self.s, now=lambda: NOW, choose=lambda seq: seq[0])
        self.capture.discovery = self.sound.discovery = self.d
        stamp = patch("tonggan.records.now", return_value=NOW.isoformat())
        stamp.start()
        self.addCleanup(stamp.stop)

    def op(self):
        return str(next(self.ids))

    def find(self, q="", mode="search", **args):
        if q:
            args["query"] = q
        return self.d.discover(self.op(), mode, **args)

    def act(self, p, action, **opts):
        if action == "consume":
            opts.setdefault("selection_id", p["selection_id"])
        if "items" in opts:
            opts["items"] = [p["groups"][i]["handle"] if type(i) == int else i for i in opts["items"]]
        return self.d.advance(p["session_id"], p["revision"], opts.pop("op", self.op()), action, **opts)

    def select(self, p, *slots):
        return self.act(p, "select", items=slots or [0])

    def take(self, p, use, **opts):
        return self.act(p, "consume", use=use, **opts)

    def photo(self, **args):
        p = dict(
            source="camera",
            title="窗户",
            location="展厅二楼",
            captured_at="2026-12-15T20:05",
            data=b64(fixture_png()),
            mime="image/png",
            regions=[BOX],
        )
        p.update(args)
        return self.lib.save(self.op(), "bundle", mode="image", payload=p)

    def unstar(self, target):
        self.lib.save(
            self.op(),
            "favorite",
            target=target,
            active=False,
            expected=self.lib.favorite_state(target["id"])["version"],
        )

    def window(self):
        self.w = self.photo(voice=b64(A), transcribe=True, shutter_ms=541)
        self.box = ref(self.w)
        self.voice = self.w["notes"][0]
        second = self.lib.save(
            self.op(), "bundle", mode="image", target=self.w["asset"], payload=dict(regions=[OTHER])
        )
        self.right = ref(second)
        self.unstar(self.right)
        with patch(
            "tonggan.traits.offline.transcribe",
            return_value=dict(text="车一开，窗上的光往后跑", version="fixed-test"),
        ):
            self.idx.drain()

    def pair(self):
        self.window()
        self.a = self.song()
        self.b = self.song("B", B)
        self.a2 = ref(
            self.lib.save(
                self.op(), "span", asset=self.lib.get(**self.a)["asset"], start_ms=3420, end_ms=9000
            )
        )
        self.idx.drain()

    def saved(self):
        self.pair()
        mix = self.s.mix([self.box, self.a], style="imagine", suggestion="灯也在赶车")
        self.s.dismiss(mix["mix_id"])
        mix = self.s.mix([self.box, self.a], style="imagine", suggestion="一起出发")
        self.c = self.s.keep(mix["mix_id"], self.op(), True, "最后一盏灯没赶上车")["record"]

    def freeze(self):
        return {
            table: [tuple(r) for r in self.lib.db.execute("SELECT * FROM " + table)]
            for table in (
                "revisions",
                "originals",
                "favorites",
                "operations",
                "trait_history",
                "trait_feedback",
                "trait_jobs",
            )
        }


class Search(Cases):
    def test_S01(self):
        self.window()
        for change in [dict(captured_at="2026-12-22"), dict(location="家"), dict(captured_at=None)]:
            self.photo(note="光往后跑", **change)
        self.idx.drain()
        before = self.freeze()
        p = self.find(ASK)
        self.assertEqual(targets(p), [self.box])
        card = p["groups"][0]
        self.assertEqual(card["match"], "full")
        self.assertEqual(card["position"]["region"], BOX)
        why = next(r for r in card["reasons"] if r.get("term") == "移动感")
        self.assertEqual((why["source"], why["quote"]), (self.voice, "往后跑"))
        self.assertTrue(why["derived_from"])
        p = self.select(p)
        page = self.capture.open("image", discovery_id=p["selection_id"])
        self.assertEqual(page["discovery"]["notes"][0]["shutter_ms"], 541)
        self.assertEqual(
            self.capture.action(page["request_id"], "file", dict(target=self.w["asset"]))["data"],
            b64(fixture_png()),
        )
        self.assertEqual(before, self.freeze())
        w2 = self.photo(source="screenshot", note="光往后跑")
        self.idx.drain()
        self.assertIn(ref(w2), targets(self.find(ASK)))
        self.assertEqual(
            targets(
                self.find(
                    ASK,
                    terms=["窗户", "移动感"],
                    filters={
                        "source": "camera",
                        "place": "展厅",
                        "time": {"field": "captured_at", "period": "last_week"},
                    },
                )
            ),
            [self.box],
        )

    def test_S02(self):
        mobile = receive(
            self.lib,
            "a" * 32,
            "b" * 32,
            dict(
                schema=1, mode="text", collectedAt="2026-12-20T23:50:00+08:00", payload={"text": "路口"}
            ),
        )
        for field, period in [("created_at", "this_week"), ("collected_at", "last_week")]:
            self.assertEqual(
                targets(self.find("路口", filters={"time": dict(field=field, period=period)})), [mobile]
            )
        v = self.photo(voice=b64(A), transcribe=True, captured_at="2026-12-23T09:00")
        five = self.photo(captured_at="2026-12-23T17:00")
        start = self.photo(captured_at="2026-12-13T16:00:00Z")
        end = self.photo(captured_at="2026-12-20T16:00:00Z")
        self.photo(captured_at=None)
        with patch(
            "tonggan.traits.offline.transcribe", return_value=dict(text="下午5点", version="test")
        ):
            self.idx.drain()
        self.assertEqual(targets(self.find("说过下午五点的照片")), [ref(v)])
        self.assertEqual(targets(self.find("下午五点拍的照片")), [ref(five)])
        self.assertFalse(targets(self.find("逐字“下午五点”")))
        p = self.find("上周拍的照片")
        self.assertEqual(len(p["groups"]), 1)
        self.assertEqual(p["groups"][0]["asset"], start["asset"])
        self.assertNotIn(ref(end), targets(p))
        self.assertEqual(self.find("上周的声音")["status"], "clarify")

    def test_S02_real_speech(self):
        from tonggan.traits import offline

        clip = offline.MODEL / "test_wavs/zh.wav"
        if not (clip.exists() and offline.PYTHON.exists()):
            self.skipTest("需安装可选的本地 SenseVoice 和随附普通话示例")
        v = self.photo(voice=b64(clip.read_bytes()), transcribe=True, captured_at="2026-12-23T09:00")
        five = self.photo(captured_at="2026-12-23T17:00")
        self.idx.drain()
        self.assertIn("下午5点", self.idx.transcript(v["notes"][0])["label"])
        self.assertEqual(targets(self.find("说过下午五点的照片")), [ref(v)])
        self.assertEqual(targets(self.find("下午五点拍的照片")), [ref(five)])
        self.assertFalse(targets(self.find("逐字“下午五点”")))

    def test_S03(self):
        r = self.photo(note="灰蓝色，像要下雨")
        both = self.photo(note="傍晚，像要下雨")
        self.say(self.op(), "傍晚，像要下雨")
        f = {"requires": ["palette"]}
        p = self.find("快下雨的傍晚", filters=f)
        self.assertEqual(targets(p), [ref(both), ref(r)])
        self.assertEqual(p["groups"][1]["missing_terms"], ["傍晚"])
        self.assertEqual(targets(self.find("快下雨的傍晚", filters=f, all_terms=True)), [ref(both)])
        self.assertEqual(self.find("快下雨的傍晚", filters=dict(f, place="操场"))["status"], "empty")

    def test_S04(self):
        self.window()
        root = self.idx.transcript(self.voice)
        self.assertTrue(targets(self.find("速度感")))
        self.s.feedback(self.op(), ref(root), "correct", "灯真的没有在移动")
        self.idx.enqueue(self.voice, force=True)
        self.idx.drain()
        self.assertFalse(targets(self.find("移动感")))
        self.assertFalse(targets(self.find("移动")))
        self.assertEqual(targets(self.find("“灯真的没有在移动”")), [self.box])
        self.assertEqual(self.lib.content(**self.voice), A)
        another = self.photo(title="移动感", voice=b64(A))
        self.assertEqual(targets(self.find("移动感")), [another["asset"]])
        self.assertFalse(targets(self.find("往后跑")))

    def test_S05(self):
        def bundle(mode, **payload):
            return self.lib.save(self.op(), "bundle", mode=mode, payload=payload)

        u = bundle("text", text="玻璃打了个哈欠")
        self.assertEqual(targets(self.find("哈欠")), [ref(u)])
        x = bundle(
            "article",
            url="https://mp.weixin.qq.com/s/example_123",
            text="海盐雨点",
            marks=[dict(start=2, end=4, excerpt="雨点")],
        )
        p = bundle(
            "pdf",
            data=b64((ROOT / "docs/inspiration-library-architecture.pdf").read_bytes()),
            marks=[dict(page=3, manual=True, excerpt="第几页的云")],
        )
        q = receive(
            self.lib,
            "c" * 32,
            "d" * 32,
            dict(
                schema=1,
                mode="qq",
                collectedAt=NOW.isoformat(),
                payload=dict(
                    url="https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV",
                    title="海浪曲",
                    at_ms=38000,
                    keep_unknown=True,
                ),
            ),
        )
        self.idx.drain()
        self.assertFalse(targets(self.find("海盐")))
        self.assertEqual(targets(self.find("海盐", filters={"include_full_text": True})), [x["asset"]])
        self.assertFalse(targets(self.find("海盐")))
        for word, target in [("雨点", ref(x)), ("第几页的云", ref(p)), ("海浪曲", q)]:
            result = self.find(word)
            sel = self.select(result)
            opened = self.take(sel, "open")["opened"]
            self.assertEqual(opened["target"], target)
            self.assertNotIn("海盐", json.dumps(opened, ensure_ascii=False))
            if word == "第几页的云":
                self.assertTrue(opened["position"]["manual"])
                self.assertEqual(opened["position"]["page"], 3)
        for cap in ("play", "rhythm"):
            self.assertFalse(targets(self.find("海浪曲", filters=dict(requires=[cap]))))

    def test_S06(self):
        for i in range(4):
            self.photo(regions=[BOX, OTHER], note="窗户窗户")
        p = self.find("窗户")
        self.assertEqual(len(p["groups"]), 3)
        self.assertEqual(len(self.act(p, "expand", items=[0])["groups"]), 3)
        p = self.find("窗户")
        n = self.act(p, "next")
        self.assertEqual(len({key["id"] for key in targets(p) + targets(n)}), 4)
        self.assertEqual(self.select(n, p["groups"][0]["handle"])["status"], "changed")
        self.assertEqual(targets(self.act(n, "back")), targets(p))
        self.assertEqual(targets(self.find("窗户")), targets(p))

        self.photo(title="彩虹", note="彩虹彩虹彩虹")
        complete = self.photo(title="彩虹", note="岸边")
        self.assertEqual(targets(self.find(terms=["彩虹", "岸边"]))[0], ref(complete))

    def test_S07(self):
        w = ref(self.photo())
        self.say(self.op(), "玻璃在伸懒腰", w)
        f = dict(favorites_only=True)
        self.assertEqual(targets(self.find("伸懒腰")), [w])
        initial = self.find(mode="explore", count=2)
        self.assertEqual(targets(initial), [w])
        self.assertEqual(targets(self.find("伸懒腰", filters=f)), [w])
        self.unstar(w)
        self.assertEqual(targets(self.find("伸懒腰")), [w])
        self.assertFalse(targets(self.find("伸懒腰", filters=f)))
        self.assertFalse(targets(self.find(mode="explore")))


class Audit(Cases):
    def test_no_replay_of_revoked_note(self):
        w = self.photo(note="私下的想法")
        p = self.select(self.find(direct=ref(w)))
        before = self.take(p, "open", op="repeat")
        self.assertTrue(before["opened"]["notes"])
        self.lib.blocked = {w["notes"][0]["id"]}
        self.assertEqual(self.take(p, "open", op="repeat")["opened"]["notes"], [])

    def test_historical(self):
        a = self.song()
        self.lib.save(self.op(), "move", target=a, start_ms=3100, end_ms=8100)
        p = self.find(direct=a)
        self.assertTrue(p["groups"][0]["historical"])
        self.assertEqual(p["groups"][0]["position"]["start_ms"], 1000)
        self.assertEqual(self.take(self.select(p), "handoff")["status"], "clarify")
        w = self.photo()["asset"]
        self.lib.save(self.op(), "metadata", target=w, title="另一个标题")
        self.assertEqual(self.find(direct=w)["groups"][0]["title"], "窗户")

    def test_full_text_expires(self):
        self.lib.save(
            self.op(),
            "bundle",
            mode="article",
            payload=dict(
                url="https://mp.weixin.qq.com/s/abcd",
                text="海盐雨点",
                marks=[dict(start=2, end=4, excerpt="雨点")],
            ),
        )
        p = self.select(self.find("海盐", filters=dict(include_full_text=True)))
        page = self.capture.open("article", discovery_id=p["selection_id"])
        self.assertIn("海盐", page["discovery"]["text"])
        now = self.act(p, "pivot", mode="search", query="雨点")
        self.assertNotIn("海盐", json.dumps(now, ensure_ascii=False))
        with self.assertRaises(LookupError):
            self.capture.open("article", discovery_id=p["selection_id"])
        self.assertNotIn("back", now["actions"])

    def test_no_region_or_handle_aliasing(self):
        self.window()
        self.s.observe(self.w["asset"], region=BOX)
        with snapshot(self.lib) as view:
            for t in view.traits(view.get(self.w["asset"])):
                self.assertNotEqual(t["evidence"][0].get("region"), BOX)
        p = self.d.discover("one", "search", query=ASK)
        self.s.feedback(self.op(), ref(self.idx.transcript(self.voice)), "correct", "天黑了")
        again = self.d.discover("one", "search", query=ASK)
        self.assertEqual(self.select(again, p["groups"][0]["handle"])["status"], "changed")

    def test_terms_still_filter_and_negation(self):
        self.window()
        self.photo(note="光往后跑", location="家")
        self.photo(note="光往后跑", captured_at="2026-12-23")
        self.say(self.op(), "这里没有下雨")
        y = self.say(self.op(), "这里没有下雨，但那边下雨了")
        self.idx.drain()
        self.assertEqual(targets(self.find(ASK, terms=["窗户", "移动感"])), [self.box])
        self.assertEqual(self.find(ASK, terms=["窗户"], filters=dict(place="家"))["status"], "clarify")
        self.assertEqual(targets(self.find("快下雨")), [y])
        self.assertEqual(len(targets(self.find("“没有下雨”"))), 2)


class Relations(Cases):
    def links(self, start, rel="history", **kw):
        return self.find(mode="related", anchor=start, relation=rel, page_size=5, **kw)

    def test_L01(self):
        self.saved()
        p = self.links(self.box)
        self.assertIn(self.c, targets(p))
        self.assertIn(self.a, targets(p))
        self.assertIn(self.box, targets(self.links(self.c)))
        self.assertIn(self.box, targets(self.links(self.a)))
        self.assertNotIn(self.a, targets(self.links(self.right)))
        self.assertFalse(targets(self.find("灯也在赶车")))
        self.unstar(self.c)
        self.assertFalse(
            next(g for g in self.links(self.box)["groups"] if g["target"] == self.c)["favorite"]
        )
        with patch("tonggan.records.now", return_value="2026-12-24T12:00:00+08:00"):
            c = ref(self.lib.save(self.op(), "supplement", target=self.c, sources=[self.b]))
        for start, other in [(self.box, self.b), (self.b, self.box), (c, self.b)]:
            card = next(g for g in self.links(start)["groups"] if g["target"] == other)
            self.assertEqual(card["reasons"][0]["kind"], "supplement")
            supplemental = next(e for e in card["reasons"][0]["edges"] if e["role"] == "supplement")
            self.assertEqual(supplemental["linked_at"], "2026-12-24T12:00:00+08:00")

    def test_L02(self):
        self.pair()
        self.assertFalse(targets(self.links(self.box, "similar", axis="疏密")))
        w = self.w["asset"]
        with patch("tonggan.traits.observe.prompt", wraps=prompt) as spy:
            out = self.take(self.select(self.find(direct=w)), "measure", confirmed=True)
            self.assertEqual(spy.call_count, 0)
            self.assertIsNone(out["question"])
        sim = self.links(w, "similar", axis="疏密")
        rev = self.links(w, "contrast", axis="疏密")
        self.assertEqual(targets(sim), [self.a])
        self.assertEqual(targets(rev), [self.b])
        reverse = self.photo(regions=[], title="反转图", data=b64(fixture_png(reverse=True)))["asset"]
        reversed_result = self.take(self.select(self.find(direct=reverse)), "measure", confirmed=True)
        self.assertTrue(
            any(r["value"].get("values") == [0.25, 0.50] for r in reversed_result["measurements"])
        )
        self.assertIn(reverse, targets(self.links(w, "contrast", axis="疏密")))
        self.assertNotIn(reverse, targets(self.links(w, "similar", axis="疏密")))
        self.assertFalse(targets(self.links(reverse)))
        self.assertIn(w, targets(self.links(reverse, "contrast", axis="疏密")))
        reason = sim["groups"][0]["reasons"][0]
        self.assertEqual(reason["left"]["value"]["values"], [0.5, 0.25])
        self.assertEqual(reason["right"]["value"]["unit"], "ms")
        self.assertNotIn(self.a2, targets(self.links(self.a, "similar", axis="疏密")))

    def test_L03(self):
        self.saved()
        second = self.say(self.op(), "又一次")
        second = ref(self.lib.save(self.op(), "supplement", target=second, sources=[self.box, self.a]))
        linked = next(g for g in self.links(self.a)["groups"] if g["target"] == self.box)
        self.assertEqual(len(linked["reasons"]), 2)
        self.lib.blocked = {second["id"]}
        self.assertNotIn(second["id"], json.dumps(self.links(self.a)))
        self.s.feedback(self.op(), ref(self.item(self.a, "先疏后密")), "dispute")
        self.assertFalse(targets(self.links(self.a, "contrast", axis="疏密")))
        moved = ref(self.lib.save(self.op(), "move", target=self.a, start_ms=1020, end_ms=8800))
        self.assertNotIn(moved, targets(self.links(self.box)))
        self.assertTrue(
            next(g for g in self.links(self.box)["groups"] if g["target"] == self.a)["historical"]
        )

    def test_L04(self):
        self.saved()
        self.assertNotIn(self.b, targets(self.links(self.a)))
        self.assertEqual(targets(self.links(self.b)), [self.lib.get(**self.b)["asset"]])
        self.assertFalse(targets(self.links(self.photo(regions=[])["asset"])))
        self.assertIn(self.a, targets(self.links(self.b, "contrast", axis="疏密")))


class Explore(Cases):
    def test_E01_E02(self):
        self.pair()
        u = ref(self.lib.save(self.op(), "bundle", mode="text", payload=dict(text="玻璃打了个哈欠")))
        wanted = [
            "image",
            self.w["asset"]["id"],
            self.box,
            "sound",
            self.lib.get(**self.a)["asset"]["id"],
            self.a,
        ]

        def choose(seq):
            if not wanted:
                return seq[0]
            want = wanted.pop(0)
            return next(v for v in seq if (ref(v) if isinstance(v, dict) else v) == want)

        self.d.choose = choose
        before = self.freeze()
        p = self.find(mode="explore", count=2)
        self.assertEqual(targets(p), [self.box, self.a])
        lock = self.act(p, "lock", items=[0])
        swapped = self.act(lock, "swap", media=["sound"], op="swap")
        self.assertEqual(targets(swapped), [self.box, self.b])
        self.assertEqual(self.act(lock, "swap", media=["sound"], op="swap"), swapped)
        back = self.act(swapped, "back")
        self.assertEqual(targets(back), [self.box, self.a])
        self.assertEqual(back["locked"], 0)
        empty = self.act(back, "swap", media=["sound"])
        self.assertEqual(empty["status"], "exhausted")
        self.assertEqual(self.freeze(), before)
        self.unstar(u)
        fresh = self.song("new")
        restarted = self.act(empty, "restart", confirmed=True)
        self.assertEqual(targets(restarted)[0], self.box)
        pool = self.d.sessions[p["session_id"]].page.pool
        self.assertIn((fresh["id"], 1), pool.eligible)
        self.assertNotIn((u["id"], 1), pool.eligible)

    def test_E03(self):
        self.assertEqual(self.find(mode="explore")["status"], "empty")
        w = self.photo(regions=[dict(BOX, x=i / 10) for i in range(8)])
        self.assertEqual(self.find(mode="explore", count=2)["status"], "single")
        single = self.find(mode="explore")
        self.assertEqual(self.act(single, "restart", confirmed=True)["status"], "exhausted")
        w2 = self.photo()
        self.assertEqual(
            self.find(mode="explore", count=2, cross_media=True)["status"], "cross_media_unavailable"
        )
        self.assertEqual(self.find(mode="explore", count=2)["status"], "same_medium")
        ids = {w["asset"]["id"], w2["asset"]["id"]}
        for first in ids:
            self.d.choose = lambda seq: first if first in seq else seq[0]
            self.assertEqual(self.find(mode="explore")["groups"][0]["asset"]["id"], first)
        self.lib.save(self.op(), "bundle", mode="text", payload=dict(text="云"))
        self.assertEqual(self.find(mode="explore", count=2)["status"], "ok")

    def test_E04(self):
        self.saved()
        p = self.find(ASK)
        h = self.act(p, "pivot", mode="related", items=[0], page_size=5)
        x = self.act(
            h,
            "pivot",
            items=[h["anchor"]["handle"], targets(h).index(self.a)],
            mode="explore",
            locked=0,
            replace=1,
            filters=dict(media=["sound"]),
        )
        self.assertEqual(targets(x), [self.box, self.b])
        original = self.act(x, "back")
        self.assertEqual(targets(original), [self.box, self.a])
        selected = self.select(original, 0, 1)
        self.assertEqual(selected["selection"][1]["position"], dict(start_ms=1000, end_ms=9000))
        self.assertIsNone(self.take(selected, "together")["hint"])

        self.unstar(self.a)
        p = self.find(ASK)
        h = self.act(p, "pivot", mode="related", items=[0], page_size=5)
        args = dict(
            items=[h["anchor"]["handle"], targets(h).index(self.a)],
            mode="explore",
            locked=0,
            filters=dict(media=["sound"]),
        )
        fresh = self.act(h, "pivot", **args)
        self.assertEqual(targets(fresh), [self.box, self.b])
        self.assertEqual(targets(self.act(fresh, "back")), [self.box, self.a])
        self.unstar(self.b)
        h = self.find(mode="related", anchor=self.box, page_size=5)
        args["items"] = [h["anchor"]["handle"], targets(h).index(self.a)]
        none = self.act(h, "pivot", **args)
        self.assertEqual(none["status"], "exhausted")
        self.assertEqual(targets(none), [self.box, self.a])

    def test_E05(self):
        self.pair()
        self.lib.save(self.op(), "bundle", mode="text", payload=dict(text="玻璃打了个哈欠"))
        self.assertEqual(len(targets(self.find(mode="explore"))), 1)
        p = self.find(mode="explore", count=2)
        self.assertEqual({g["mode"] for g in p["groups"]}, {"image", "sound"})
        self.assertEqual(targets(self.take(self.select(p, 0, 1), "together")), targets(p))


class Handoff(Cases):
    def test_H01(self):
        self.pair()
        p = self.find(mode="explore", count=2)
        lock = self.act(p, "lock", items=[0])
        x = self.act(lock, "swap", op="first")
        self.assertEqual(self.act(lock, "swap", op="second")["status"], "stale")
        self.assertEqual(self.act(lock, "swap", op="first"), x)
        self.lib.blocked = {targets(x)[1]["id"]}
        replay = self.act(lock, "swap", op="first")
        self.assertEqual(len(targets(replay)), 1)
        self.assertNotIn(targets(x)[1]["id"], json.dumps(replay))
        other = Discovery(self.lib)
        self.assertEqual(other.advance(p["session_id"], 1, "z", "back")["status"], "expired")
        self.lib.owner = "another"
        self.assertEqual(self.act(x, "back")["status"], "expired")

    def test_H02(self):
        self.pair()
        before = self.freeze()
        p = self.select(self.find(mode="explore", count=2), 0, 1)
        combo = self.take(p, "together")
        self.act(combo, "close")
        self.assertEqual(before, self.freeze())
        p = self.select(self.find(mode="explore", count=2), 0, 1)
        combo = self.take(p, "together")
        hint = self.take(combo, "hint", confirmed=True, op="idea")
        self.assertTrue(hint["hint"])

        def keep():
            return self.take(
                hint, "keep", confirmed=True, hint_operation="idea", text="光跑得比小车还快", op="store"
            )

        saved = keep()
        self.assertEqual(saved, keep())
        self.assertEqual(len(self.lib.favorites()), 1)
        with Library(self.root, readonly=True) as reopened:
            new = Discovery(reopened).discover("x", "search", query="光跑得比小车还快")
            self.assertEqual(targets(new), [saved["saved"]["record"]])
            self.assertEqual([ref(i) for i in reopened.get(**targets(new)[0])["sources"]], targets(p))

    def test_H03(self):
        self.pair()

        def make():
            p = self.find(ASK)
            return self.act(p, "pivot", mode="explore", items=[0], count=2, filters={"media": ["sound"]})

        p = make()
        sel = self.select(make(), 0, 1)
        combo = self.take(self.select(make(), 0, 1), "together")
        self.s.feedback(self.op(), ref(self.idx.transcript(self.voice)), "correct", "今天没有移动")
        self.assertEqual(self.select(p, 0, 1)["status"], "changed")
        self.assertEqual(self.take(sel, "together")["status"], "changed")
        self.assertEqual(
            self.take(combo, "keep", confirmed=True, text="拒绝旧依据")["status"], "changed"
        )
        with self.assertRaises(LookupError):
            self.s.keep(combo["mix_id"], self.op(), True, "不能经原入口绕过")
        self.assertFalse(self.lib.favorites())
        child = self.say(self.op(), "自己的话", self.a)
        self.lib.blocked = {self.a["id"]}
        result = self.find("自己的话")
        self.assertEqual(targets(result), [child])
        self.assertNotIn(self.a["id"], json.dumps(result))
        self.assertEqual(self.take(self.select(result), "handoff")["status"], "clarify")

    def test_H04(self):
        self.pair()

        def listen(t):
            p = self.select(self.find(direct=t))
            info = self.sound.open("listen", discovery_id=p["selection_id"])
            args = {k: info[k] for k in ("request_id", "selection_id", "source")}
            return lambda: self.sound.audio(**args)["audio"]

        read = listen(self.a2)
        self.assertEqual(base64.b64decode(read()), self.lib.content(**self.a2))
        self.lib.blocked = {self.a2["id"]}
        with self.assertRaises(LookupError):
            read()
        pdf = self.lib.save(
            self.op(),
            "bundle",
            mode="pdf",
            payload=dict(
                data=b64((ROOT / "docs/inspiration-library-architecture.pdf").read_bytes()),
                marks=[dict(page=3, excerpt="手录", manual=True)],
            ),
        )
        for target, mode, action, payload in [
            (self.box, "image", "file", dict(target=self.w["asset"])),
            (ref(pdf), "pdf", "page", dict(page=3)),
        ]:
            selection = self.select(self.find(direct=target))
            page = self.capture.open(mode, discovery_id=selection["selection_id"])
            self.assertTrue(self.capture.action(page["request_id"], action, payload))
            self.lib.blocked = {target["id"]}
            with self.assertRaises(LookupError):
                self.capture.action(page["request_id"], action, payload)
        self.lib.blocked = set()
        with Library(self.root, traits_enabled=False) as lib:
            d = Discovery(lib)
            p = d.discover("pair", "explore", count=2)
            self.assertEqual(len(targets(p)), 2)
            self.assertNotIn("移动感", json.dumps(p, ensure_ascii=False))
            p = d.advance(
                p["session_id"],
                p["revision"],
                "choose",
                "select",
                items=[g["handle"] for g in p["groups"]],
            )
            self.assertEqual(
                d.advance(
                    p["session_id"],
                    p["revision"],
                    "mix",
                    "consume",
                    use="together",
                    selection_id=p["selection_id"],
                )["status"],
                "clarify",
            )
            for slot in (0, 1):
                current = d.advance(
                    p["session_id"],
                    p["revision"],
                    f"read-{slot}",
                    "consume",
                    selection_id=p["selection_id"],
                    use="open",
                    slot=slot,
                )
                self.assertEqual(current["opened"]["target"], targets(p)[slot])
                p = current
            for use in ("hint", "keep"):
                refused = d.advance(
                    p["session_id"],
                    p["revision"],
                    use,
                    "consume",
                    selection_id=p["selection_id"],
                    use=use,
                    confirmed=True,
                    text="不应写入",
                )
                self.assertEqual(refused["status"], "clarify")
        read = listen(self.b)
        with self.lib.db:
            self.lib.db.execute(
                "UPDATE originals SET data=? WHERE owner=? AND sha256=?",
                (b"bad", self.lib.owner, self.lib.get(**self.lib.get(**self.b)["asset"])["sha256"]),
            )
        with self.assertRaises(LookupError):
            read()

    def test_H05(self):
        self.pair()
        with patch("tonggan.traits.observe.prompt", wraps=prompt) as spy:
            p = self.select(self.find(direct=self.w["asset"]))
            m = self.take(p, "measure", confirmed=True)
            self.assertEqual(spy.call_count, 0)
            self.assertIsNone(m["question"])
            hinted = self.take(m, "hint", confirmed=True, intent="留白")
            self.assertTrue(hinted["hint"])
            self.assertEqual(spy.call_count, 1)
        p = self.act(self.find(mode="explore", count=2), "lock", items=[0])
        combo = self.take(self.select(p, 0, 1), "together")
        self.assertIsNone(combo["hint"])
        self.assertEqual(self.take(combo, "hint")["status"], "clarify")
        hint = self.take(combo, "hint", confirmed=True, op="asked")
        self.assertTrue(hint["hint"])
        cancelled = self.act(hint, "cancel_hint", hint_operation="asked")
        self.assertNotIn("hint", cancelled)
        self.assertEqual(cancelled["locked"], 0)
        self.assertEqual(targets(cancelled), targets(p))
        self.assertEqual(self.take(combo, "hint", confirmed=True, op="asked")["status"], "stale")
        p = self.select(self.find(mode="explore", count=2), 0, 1)
        combo = self.take(p, "together")
        saved = self.take(combo, "keep", confirmed=True, text="风往前走")
        record = self.lib.get(**saved["saved"]["record"])
        self.assertEqual(record["author"], "child")
        self.assertIsNone(record["association"]["proposed_by"])


class MoreCases(Cases):
    def test_contradiction(self):
        self.pair()
        self.say(self.op(), "越来越远", self.a)
        self.idx.drain()
        for relation in ("similar", "contrast"):
            self.assertEqual(
                self.find(mode="related", anchor=self.a, relation=relation)["status"], "clarify"
            )

    def test_alignment(self):
        q = receive(
            self.lib,
            "c" * 32,
            "d" * 32,
            dict(
                schema=1,
                mode="qq",
                collectedAt=NOW.isoformat(),
                payload=dict(
                    url="https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV",
                    title="海浪曲",
                    at_ms=38000,
                    keep_unknown=True,
                ),
            ),
        )
        local = self.lib.save(
            self.op(),
            "bundle",
            mode="qq",
            target=q,
            payload=dict(audio=b64(A), local_ms=3000, matched=True, listened=True),
        )
        edge = self.lib._current("alignment")[0]
        for blocked in (
            edge,
            edge["external"],
            edge["local"],
            edge["external_asset"],
            edge["local_asset"],
        ):
            self.lib.blocked = set()
            p = self.find(mode="related", anchor=q)
            i = targets(p).index(local["items"][0])
            self.lib.blocked = {blocked["id"]}
            self.assertEqual(self.select(p, i)["status"], "changed")
            fresh = self.find(mode="related", anchor=q)
            self.assertNotIn(local["items"][0], targets(fresh))
            self.assertNotIn(blocked["id"], json.dumps(fresh))

    def test_last_one(self):
        for i in range(3):
            self.photo()
        first = self.find(mode="explore", count=2)
        second = self.act(first, "swap")
        self.assertEqual(second["status"], "one_left")
        last = self.act(second, "swap", count=1)
        self.assertEqual(len(targets(last)), 1)
        self.assertNotIn(targets(last)[0], targets(first))
        restored = self.act(last, "back")
        self.assertEqual(targets(restored), targets(first))
        self.assertEqual(restored["status"], "exhausted")
        self.assertEqual(self.act(restored, "swap")["status"], "exhausted")
        self.song()
        self.song("B", B)
        p = self.find(mode="explore", count=2)
        only = self.act(p, "swap", media=["sound"])
        self.assertEqual(only["status"], "one_left")
        remaining = self.act(only, "swap", count=1)
        self.assertEqual(remaining["status"], "single")
        self.assertEqual(remaining["groups"][0]["mode"], "sound")

    def test_recheck_unseen(self):
        songs = [self.song(str(i)) for i in range(3)]
        self.idx.drain()
        for remaining in (1, 0):
            p = self.find(mode="explore", filters=dict(requires=["rhythm"]))
            first = targets(p)[0]
            unseen = [r for r in songs if first != r and not self.idx.feedback_for(r, "先疏后密")]
            self.s.feedback(self.op(), ref(self.item(unseen[0], "先疏后密")), "dispute")
            x = self.act(p, "swap")
            if remaining:
                self.assertEqual(targets(x), unseen[1:])
            else:
                self.assertEqual(x["status"], "exhausted")
                self.assertEqual(targets(x), [first])

    def test_selection_expiry_and_retries(self):
        self.pair()
        p = self.take(self.select(self.find(mode="explore", count=2), 0, 1), "together")
        previous = p["selection_id"]
        page = self.sound.open("listen", discovery_id=previous, slot=1)
        args = {k: page[k] for k in ("request_id", "selection_id", "source")}
        with self.assertRaises(ValueError):
            self.s.mix([self.box, self.b], previous=p["mix_id"], locked=[self.box])
        new = self.act(p, "swap", replace=1)
        self.assertNotIn("selection_id", new)
        with self.assertRaises(LookupError):
            self.sound.audio(**args)
        self.assertTrue(self.s.keep(p["mix_id"], self.op(), True, "原搭配")["saved"])
        returned = self.act(new, "back")
        with self.assertRaises(LookupError):
            self.sound.audio(**args)
        self.take(self.select(returned, 0, 1), "together")
        with self.assertRaises(LookupError):
            self.s.keep(p["mix_id"], self.op(), True, "已替换")
        self.assertNotIn("title", self.sound.close(page["request_id"], page["selection_id"], True))
        sel = self.select(self.find(direct=self.a))
        info = self.sound.open("listen", discovery_id=sel["selection_id"])
        self.lib.blocked = {self.a["id"]}
        for i in range(2):
            with self.assertRaises(LookupError):
                self.sound.result(info["request_id"])
            self.lib.blocked = set()

    def test_pinned_receipts(self):
        for _ in range(3):
            self.photo()
        p = self.take(self.select(self.find("窗户"), 0, 1), "together")
        self.lib.blocked = {targets(p)[2]["id"]}
        for _ in range(2):
            saved = self.take(p, "keep", text="这两扇窗", confirmed=True, op="save")
            self.assertTrue(saved["saved"]["saved"])
        self.assertEqual(len(self.lib.favorites()), 1)
        self.lib.blocked = set()
        measure = self.select(self.find("窗户"))
        m = self.take(measure, "measure", confirmed=True, op="read")
        trait = m["measurements"][0]["trait"]
        self.s.feedback(self.op(), trait, "dispute")
        self.assertNotIn(
            trait["id"], json.dumps(self.take(measure, "measure", confirmed=True, op="read"))
        )
        p = self.select(self.find("窗户"), 0, 1)
        first = self.take(p, "hint", confirmed=True, op="again")
        self.assertTrue(first["hint"])
        self.assertNotIn("hint", self.take(p, "hint", confirmed=True, op="again"))
        self.assertEqual(
            self.take(p, "hint", confirmed=True, op="again", intent="changed")["status"], "stale"
        )

    def test_single_hint_does_not_observe_pair(self):
        self.pair()
        both = self.select(self.find(mode="explore", count=2), 0, 1)
        with (
            patch.object(self.s, "mix", wraps=self.s.mix) as mix,
            patch.object(self.s, "observe", wraps=self.s.observe) as observe,
        ):
            request = dict(confirmed=True, intent="只看照片")
            self.assertEqual(self.take(both, "hint", slot=0, **request)["status"], "clarify")
            observe.assert_not_called()
            mix.assert_not_called()
            single = self.select(both, 0)
            result = self.take(single, "hint", **request)
            self.assertTrue(result["hint"])
            observe.assert_called_once_with(targets(both)[0], intent="只看照片")
            mix.assert_not_called()

    def test_expiration_and_recovery(self):
        self.pair()
        p = self.find(ASK)
        pair = self.act(p, "pivot", items=[0], mode="explore", replace=1, filters=dict(media=["sound"]))
        self.assertEqual(targets(pair)[0], self.box)
        self.assertEqual(len(targets(pair)), 2)
        another = self.find(mode="explore", count=2)
        self.lib.blocked = {targets(another)[1]["id"]}
        remaining = self.act(another, "swap")
        self.assertEqual(remaining["status"], "changed")
        self.assertEqual(targets(remaining), [targets(another)[0]])
        self.lib.blocked = {self.box["id"]}
        changed = self.act(pair, "swap")
        self.assertEqual(changed["status"], "changed")
        self.assertEqual(targets(changed), [targets(pair)[1]])
        self.assertNotIn(self.box["id"], json.dumps(changed))
        sel = self.select(changed)
        self.d.sessions[sel["session_id"]].touched -= 1801
        self.assertEqual(self.take(sel, "open")["status"], "expired")
        with self.assertRaises(LookupError):
            self.d.ticket(sel["selection_id"])
        self.assertEqual(self.find("窗户", filters=dict(place="操场"))["status"], "empty")
        self.assertEqual(
            self.take(self.select(self.find(direct=self.a)), "open")["opened"]["target"], self.a
        )

    def test_expression_time_and_medium(self):
        with patch("tonggan.records.now", return_value="2026-12-15T12:00:00+08:00"):
            old = ref(self.photo())
        note = self.say(self.op(), "后来补的一句", old)
        self.assertEqual(targets(self.find("后来补")), [old])
        for f in (dict(time=dict(field="expressed_at", period="today")), dict(media=["expression"])):
            p = self.find(filters=f)
            self.assertEqual(targets(p), [note])
            self.assertEqual(self.take(self.select(p), "read")["opened"]["text"], "后来补的一句")
            self.assertFalse(targets(self.find(filters=dict(f, favorites_only=True))))

    def test_same_recording_three_scopes(self):
        self.pair()
        original = self.lib.get(**self.a)["asset"]
        p = self.find("A", filters={"media": ["sound"]})
        self.assertEqual(len(targets(p)), 1)
        expanded = self.act(p, "expand", items=[0])
        self.assertCountEqual(targets(expanded), [self.a, self.a2, original])
        selected = self.select(expanded, 0, 1, 2)
        for slot, target in enumerate(targets(selected)):
            page = self.sound.open("listen", discovery_id=selected["selection_id"], slot=slot)
            self.assertEqual(page["target"], target)
            b = self.sound.audio(**{k: page[k] for k in ("request_id", "selection_id", "source")})
            self.assertEqual(base64.b64decode(b["audio"]), self.lib.content(**target))

    def test_pending_phone_and_private_inputs(self):
        entry = dict(
            schema=1,
            mode="image",
            collectedAt=NOW.isoformat(),
            payload=dict(
                title="手机窗户",
                source="camera",
                data=b64(fixture_png()),
                mime="image/png",
                regions=[BOX],
                note="玻璃藏着一片云",
            ),
        )
        with Library(self.root, owner="another") as other:
            foreign = receive(other, "a" * 32, "c" * 32, entry)
        pending = self.sound.open("create")
        req = {k: pending[k] for k in ("request_id", "selection_id")}
        clip = self.sound.stage(**req, audio=b64(A), title="临时声音")
        self.sound.confirm(**req, source=clip["source"], action="use", start_ms=1000, end_ms=9000)
        self.assertFalse(targets(self.find("临时声音")))
        self.assertFalse(targets(self.find("玻璃藏着一片云")))
        self.assertFalse(targets(self.find(mode="explore")))
        own = receive(self.lib, "a" * 32, "b" * 32, entry)
        before = self.freeze()
        p = self.find("玻璃藏着一片云")
        self.assertEqual(targets(p), [own])
        self.assertNotIn(foreign["id"], json.dumps(p))
        self.assertEqual(p["groups"][0]["processing"], "pending")
        self.assertEqual(self.take(self.select(p), "open")["opened"]["position"]["region"], BOX)
        self.assertEqual(self.freeze(), before)
