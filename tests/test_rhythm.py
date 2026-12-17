"""运行离线样例，任何测试都不连接 Ardot。"""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".agents/skills/tonggan-create/scripts/rhythm.py"
CATALOG = ROOT / "examples/star-rhythm/library.json"


class RhythmTest(unittest.TestCase):
    def command(self, name, mode="audio", catalog=CATALOG):
        return subprocess.run([sys.executable, str(SCRIPT), str(catalog), name, "--mode", mode],
                              capture_output=True, text=True, check=False)

    def plan(self, *args, **kwargs):
        result = self.command(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_actual_intervals(self):
        for name, intervals in [("beat-a", [3000, 2000, 1500, 700, 500]),
                                ("beat-b", [500, 700, 1500, 2000, 3000])]:
            out = self.plan(name)
            self.assertEqual(out["stage"], "preview")
            self.assertEqual(out["basis"], "waveform")
            self.assertEqual(out["source"], {"id": name, "version": 1,
                                             "start_ms": 1000, "end_ms": 9000})
            t = out["onsets_ms_in_clip"]
            self.assertEqual([b-a for a, b in zip(t, t[1:])], intervals)
            self.assertEqual(out["centers"], [round(x/7700, 6) for x in t])

    def test_manual_is_labelled(self):
        for mode in ["closer", "apart"]:
            result = self.plan("beat-a", mode)
            self.assertEqual(result["basis"], "manual")
            self.assertEqual(result["onsets_ms_in_clip"], [])
            self.assertEqual(len(result["centers"]), 6)

    def test_invalid_ids_and_type(self):
        for name in ["missing", "phrase-a"]:
            result = self.command(name)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_only_onsets_inside_clip_and_no_guessing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            catalog = root / "test.json"
            def fixture(start, end, file="test.wav", copies=1):
                record = dict(id="local", version=3, type="music", file=file,
                              start_ms=start, end_ms=end)
                catalog.write_text(json.dumps({"items": [record]*copies}), encoding="utf8")
            samples = [0]*8000
            for i in (0, 1600, 4000, 6400):
                samples[i] = 26000
            with wave.open(str(root / "test.wav"), "wb") as wav:
                wav.setparams((1, 2, 8000, 8000, "NONE", "not compressed"))
                wav.writeframes(struct.pack("<8000h", *samples))
            fixture(200, 800)
            self.assertEqual(self.plan("local", catalog=catalog)["onsets_ms_in_clip"], [0, 300])
            for params in [(100, 150), (400, 700), (0, 2000), (10, 0),
                           (0, 900, "test.wav", 2), (0, 900, "missing.wav"),
                           (0, 900, str(CATALOG.parent / "beat-a.wav"))]:
                fixture(*params)
                result = self.command("local", catalog=catalog)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
