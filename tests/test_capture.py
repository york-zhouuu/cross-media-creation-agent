import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tonggan import links
from tonggan.capture import Capture
from tonggan.records import Library, ref, Conflict

ROOT = Path(__file__).resolve().parents[1]
URL = "https://y.qq.com/n/ryqq/songDetail/0039MnYb0qxYhV"


def encoded(data):
    return base64.b64encode(data).decode()


class CaptureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = self.enterContext(Library(tmp.name))
        self.session = Capture(self.lib)

    def open(self, mode, target=None):
        return self.session.open(mode, target)["request_id"]

    def save(self, key, **p):
        return self.session.action(key, "save", p)["record"]

    def verify(self, key, status):
        with patch("tonggan.links.probe", return_value=status):
            self.session.action(key, "verify", dict(url=URL))

    def test_link_classification(self):
        def fetch(title):
            return lambda _: (200, None, "<title>"+title+"</title>")
        self.assertEqual(links.probe(URL, fetch("一首歌 - 歌手 - QQ音乐")), "available")
        self.assertEqual(links.probe(URL, fetch("QQ音乐")), "unknown")
        self.assertEqual(links.probe(URL, fetch("歌曲不存在")), "unavailable")
        self.assertEqual(links.probe(URL, lambda p:(410,None,"")), "unavailable")
        self.assertEqual(links.probe(URL, lambda p:(302,"https://example.com/a","")), "unknown")
        for bad in ("https://y.qq.com.invalid/a/song/abc","file:///tmp/demo",
                    "https://y.qq.com@localhost/a/song/abc","https://y.qq.com/n/ryqq/albumDetail/aa"):
            with self.assertRaises(ValueError):
                links.qq_url(bad)

    def test_qq_recheck_and_confirm(self):
        key=self.open("qq")
        self.verify(key,"available")
        voice=encoded((ROOT/"examples/star-rhythm/beat-a.wav").read_bytes())
        p=dict(url=URL,at_ms=38000,note="雨点",voice=voice)
        saved=self.save(key,**p)
        self.assertEqual(self.save(key,**p),saved)
        point=ref(saved)
        self.assertEqual(len(self.lib.expressions(**point)),2)
        self.assertEqual(self.session.search("雨点")["matches"][0]["target"],point)
        key=self.open("qq",point)
        self.verify(key,"unavailable")
        self.save(key,refresh=True)
        old=self.session.open("qq",point)
        self.assertEqual(old["record"]["verification"]["status"],"unavailable")
        self.assertFalse(old["record"]["playable"])
        self.assertEqual(old["notes"][0]["text"],"雨点")
        self.session.action(old["request_id"],"cancel")
        self.assertEqual(self.lib.favorites("asset"),[])
        key=self.open("qq",point)
        args=dict(audio=voice,local_ms=3000,matched=True)
        with self.assertRaises(ValueError):
            self.save(key,**args)
        with self.assertRaises(ValueError):
            self.save(key,**dict(args,local_ms=300000),listened=True)
        self.assertEqual(len(self.lib._current("asset")),1)
        linked=self.save(key,**args,listened=True)
        local,=linked["items"]
        external,=self.lib.read("record",**point)
        stored,=self.lib.read("record",**local)
        self.assertEqual(stored["alignments"],external["alignments"])
        self.assertEqual((external["at_ms"],stored["at_ms"]),(38000,3000))
        self.assertEqual(external["original"]["url"],URL)

    def test_unavailable_and_unknown(self):
        key=self.open("qq")
        self.verify(key,"unavailable")
        with self.assertRaises(ValueError):
            self.save(key,url=URL,keep_unknown=True)
        self.verify(key,"unknown")
        with self.assertRaises(ValueError):
            self.save(key,url=URL)
        saved=self.save(key,url=URL,keep_unknown=True)
        row,=self.lib.read("record",**ref(saved))
        self.assertEqual(row["verification"]["status"],"unknown")
        self.assertFalse(row["playable"])

    def test_multiple_areas_and_version(self):
        with ZipFile(ROOT/"docs/examples/obsidian-links.zip") as z:
            raw=z.read("通感关联样例/素材/夜路.png")
        p=dict(mime="image/png",data=encoded(raw),source="screenshot",url="https://example.org/video",
               video_ms=16800,location="杭州",captured_at="2026-01-03T08:15:00+08:00")
        key=self.open("image")
        with self.assertRaises(ValueError):
            self.save(key,**p,regions=[dict(x=.9,y=.5,w=.2,h=.2)])
        self.assertEqual(len(self.lib._current("asset")),0)
        regions=[dict(x=.1,y=.2,w=.4,h=.4),dict(x=.2,y=.25,w=.3,h=.5)]
        saved=self.save(key,**p,regions=regions,note_index=1,note="晚霞")
        self.assertEqual(ref(saved),saved["items"][1])
        self.assertEqual(self.lib.content(**ref(saved)),raw)
        first,second=self.lib.spans(**saved["asset"])
        self.assertEqual([first["region"],second["region"]],regions)
        self.assertFalse(self.lib.expressions(**ref(first)))
        self.assertEqual(self.lib.expressions(**ref(second))[0]["text"],"晚霞")
        key=self.open("image",ref(first))
        self.lib.save("meta","metadata",target=saved["asset"],title="新名字")
        with self.assertRaises(Conflict):
            self.save(key,regions=regions)
        self.assertEqual(self.lib.get(**saved["asset"])["location"],"杭州")

    def test_excerpt_validation_and_search(self):
        key=self.open("article")
        url="https://mp.weixin.qq.com/s/example_123"
        source="一片🌧的夜空"
        for p in (dict(url="https://example.com",marks=[]),dict(url=url,marks=[dict(start=2,end=4,excerpt="雨")])):
            with self.assertRaises(ValueError):
                self.save(key,text=source,**p)
        r=self.save(key,text=source,url=url,marks=[dict(start=3,end=6,excerpt="的夜空")],note="有光")
        for text in ("有光","的夜空"):
            self.assertEqual(self.session.search(text)["matches"][0]["target"],ref(r))
        from tonggan.traits.jobs import Jobs
        Jobs(self.lib).drain()
        self.assertEqual([m["target"] for m in self.session.search("夜空")["matches"]],[ref(r)])
        self.assertFalse(self.session.search("一片")["matches"])
        full=self.session.search("一片",include_full_text=True)["matches"]
        self.assertEqual([m["target"] for m in full],[r["asset"]])
        self.assertEqual(self.lib.get(**r["asset"])["text"],source)
        self.assertEqual(self.lib.get(**ref(r))["excerpt"],"的夜空")
        with self.assertRaises(ValueError):
            self.save(self.open("text"),text=" ")
        line=self.save(self.open("text"),text="像一盏灯")
        self.assertEqual(self.lib.get(**ref(line))["author"],"child")
        other=self.enterContext(Library(self.lib_root(),owner="different"))
        self.assertFalse(Capture(other).search("有光")["matches"])
        with self.assertRaises(LookupError):
            Capture(other).open("article",ref(r))

    def lib_root(self):
        return Path(self.lib.db.execute("PRAGMA database_list").fetchone()[2]).parent

    def test_pdf_wrong_page_and_manual_entry(self):
        pdf=(ROOT/"docs/inspiration-library-architecture.pdf").read_bytes()
        key=self.open("pdf")
        for m in [dict(page=5000,manual=True,excerpt="原句"),dict(page=1,start=0,end=2,excerpt="假的")]:
            with self.assertRaises(ValueError):
                self.save(key,data=encoded(pdf),marks=[m])
        saved=self.save(key,data=encoded(pdf),marks=[dict(page=3,manual=True,excerpt="手录这句话")])
        self.assertEqual(self.lib.content(**ref(saved)),pdf)
        self.assertTrue(self.lib.get(**ref(saved))["manual"])
        self.assertEqual(self.session.search("手录")["matches"][0]["target"],ref(saved))
        with self.assertRaises(ValueError):
            Capture(self.lib).action(key,"result")
