"""Seed the Codex integration demonstration in an empty scratch library."""

from datetime import datetime, timedelta
from pathlib import Path
import json
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_traits import A, B, BOX, b64, fixture_png
from tonggan.records import Library, ref
from tonggan.mobile import receive
from tonggan.traits.session import TraitSession


def seed(root):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("仅对空测试目录建立样例")
    with Library(root) as lib:
        now = datetime.now().astimezone()
        image = dict(
            title="窗户",
            source="camera",
            data=b64(fixture_png()),
            mime="image/png",
            regions=[BOX],
            location="展厅二楼",
            captured_at=(now - timedelta(days=7)).isoformat(),
            voice=b64(A),
            transcribe=True,
            shutter_ms=541,
        )
        w = receive(
            lib,
            "a" * 32,
            "b" * 32,
            dict(schema=1, mode="image", collectedAt=now.isoformat(), payload=image),
        )
        voice = ref(lib.expressions(**w)[0])

        def drum(title, data):
            return ref(
                lib.save(
                    title, "capture", data=data, title=title, position=dict(start_ms=1000, end_ms=9000)
                )
            )

        a = drum("鼓点甲", A)
        b = drum("鼓点乙", B)
        s = TraitSession(lib)
        with patch(
            "tonggan.traits.offline.transcribe",
            return_value=dict(text="车一开，窗上的光往后跑", version="fixed-demo"),
        ):
            s.index.drain()
        mix = s.mix([w, a], style="imagine", suggestion="灯也在赶车")
        c = s.keep(mix["mix_id"], "keep", True, "最后一盏灯没赶上车")["record"]
        s.index.drain()
        return dict(w=w, voice=voice, a=a, b=b, c=c)


if __name__ == "__main__":
    print(json.dumps(seed(Path(sys.argv[1]))))
