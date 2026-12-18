"""P1.2 本机授权与写入契约。操作页另由 Codex 端到端测试覆盖。"""
import base64
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

from tonggan.records import Library, ref, Conflict, SaveFailed
from tonggan.sound import SoundSession, EXAMPLES


def key(info):
    return {k: info[k] for k in ("request_id", "selection_id")}


def confirm(page, start=3420, end=9000):
    return dict(**key(page), source=page["source"], action="span", start_ms=start, end_ms=end)


class SoundTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lib = self.enterContext(Library(self.root))
        self.s = SoundSession(self.lib)

    def test_direct(self):
        row = self.s.manage("one", "whole", "beat-a")
        self.assertEqual(self.lib.favorites("asset"), [row])
        self.assertEqual(self.s.manage("one", "whole", "beat-a"), row)
        self.assertEqual(self.lib.content(**ref(row)), (EXAMPLES / "beat-a.wav").read_bytes())
        note = self.s.manage("two", "text", ref(row), text="像雨")
        self.assertEqual(self.lib.expressions(**ref(row)), [note])
        with self.assertRaises(ValueError):
            self.s.open("comment")
        with self.assertRaises(ValueError):
            self.s.open(target="/etc/hosts")

    def test_import_failed_or_silent(self):
        page = self.s.open()
        for data in (b"", b"not music", (EXAMPLES / "beat-a.wav").read_bytes()[:-10]):
            with self.assertRaises(ValueError):
                self.s.stage(**key(page), title="坏文件", audio=base64.b64encode(data))
        self.assertEqual(self.lib._current("asset"), [])
        buf = BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 8000, 8000, "NONE", ""))
            wav.writeframes(bytes(16000))
        staged = self.s.stage(**key(page), title="安静", audio=base64.b64encode(buf.getvalue()))
        sound = self.s.confirm(**key(page), source=staged["source"], action="whole")
        self.assertEqual(self.lib.content(**sound["selection"]["record"]), buf.getvalue())

    def test_io_retry(self):
        page = self.s.open(target="beat-a")
        args = confirm(page)
        self.lib.db.execute("CREATE TEMP TRIGGER fail BEFORE INSERT ON operations "
                            "BEGIN SELECT RAISE(ABORT,'write failed'); END")
        with self.assertRaises(SaveFailed):
            self.s.confirm(**args)
        self.assertEqual(self.s.result(**key(page))["state"], "pending")
        self.assertEqual(self.lib._current("asset"), [])
        self.lib.db.execute("DROP TRIGGER fail")
        result = self.s.confirm(**args)
        self.assertEqual(self.s.confirm(**args), result)
        with self.assertRaises(ValueError):
            self.s.confirm(**dict(args, start_ms=3000))
        self.assertEqual(len(self.lib.favorites("span")), 1)
        self.assertEqual(self.lib.favorites("asset"), [])

    def test_bounds_and_stale(self):
        a = self.s.manage("song", "whole", "beat-a")
        page = self.s.open(target=ref(a))
        for start, end in [(-1, 1), (1, 12001), (4, 4), (4, 3), (2.2, 4)]:
            with self.assertRaises(ValueError):
                self.s.confirm(**confirm(page, start, end))
        self.lib.save("new", "metadata", target=ref(a), title="改名")
        with self.assertRaises(Conflict):
            self.s.confirm(**confirm(page))
        self.assertEqual(self.lib.spans(a["id"]), [])

    def test_session_isolation(self):
        page = self.s.open(target="beat-a")
        with self.assertRaises(ValueError):
            SoundSession(self.lib).result(**key(page))
        with self.assertRaises(ValueError):
            self.s.confirm(**dict(confirm(page), selection_id="wrong"))
        with self.assertRaises(ValueError):
            self.s.confirm(**dict(confirm(page), source={"id":"beat-b","version":1}))
        with self.assertRaises(ValueError):
            self.s.confirm(**dict(confirm(page), action="use"))
        self.s.close(**key(page), cancel=True)
        self.assertEqual(self.s.result(**key(page))["state"], "cancelled")
        with self.assertRaises(ValueError):
            self.s.confirm(**confirm(page))
        with patch("tonggan.sound.monotonic", return_value=10**15):
            with self.assertRaisesRegex(ValueError, "过期"):
                self.s.result(**key(page))
        self.assertFalse(self.lib._current("asset"))
