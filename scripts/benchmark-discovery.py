"""P3 local acceptance. Usage: python3.11 scripts/benchmark-discovery.py 100 30"""

from datetime import datetime, timezone
from pathlib import Path
import json, platform, resource, statistics, sys, tempfile, time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_traits import fixture_png, BOX, b64
from tonggan.records import Library, ref
from tonggan.discovery.session import Discovery
from tonggan.traits.index import trait, TraitIndex

n = int(sys.argv[1])
repeat = int(sys.argv[2])
import subprocess


def build(lib):
    payload = dict(
        data=b64(fixture_png()),
        mime="image/png",
        title="窗户",
        source="camera",
        captured_at="2026-12-15T20:05",
        location="展厅",
        regions=[BOX, dict(BOX, x=0.7)],
        note="光往后跑",
    )
    idx = TraitIndex(lib)
    docs = [
        trait(word, "fixture", [dict(quote="光往后跑")])
        for word in ["移动感", "向后", "风", "车站", "窗边"]
    ]
    for i in range(n):
        payload["data"] = b64(fixture_png(marker=f"{i:04d}"))
        item = lib.save("bench" + str(i), "bundle", mode="image", payload=payload)
        with lib.db:
            lib.db.execute("BEGIN IMMEDIATE")
            idx.publish(item["notes"][0], docs)
    return ref(item)


def measure(tmp, anchor, name):
    begin = time.perf_counter()
    with Library(tmp, readonly=True) as lib:
        d = Discovery(lib, now=lambda: datetime(2026, 12, 23, tzinfo=timezone.utc))
        kw = {
            "search": dict(mode="search", query="上周在展厅拍的有移动感的窗户"),
            "history": dict(mode="related", anchor=anchor),
            "similar": dict(mode="related", anchor=anchor, relation="similar"),
            "explore": dict(mode="explore", count=2),
            "swap": {},
        }[name]
        timings = []
        if name == "swap":
            p = d.discover("base", "explore", count=2)
        ready = (time.perf_counter() - begin) * 1000
        for i in range(repeat + 1):
            start = time.perf_counter()
            op = name + str(i)
            p = (
                d.advance(p["session_id"], p["revision"], op, "swap")
                if name == "swap"
                else d.discover(op, **kw)
            )
            timings.append((time.perf_counter() - start) * 1000)
            assert p["groups"] and p["status"] in ("ok", "same_medium"), p["status"]
        warm = sorted(timings[1:])
        values = [timings[0], statistics.median(warm), warm[int(0.95 * repeat + 0.999) - 1]]
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return dict(
            ms=[round(v, 2) for v in values],
            setup_ms=round(ready, 2),
            rss_mib=round(rss / (1024**2 if sys.platform == "darwin" else 1024), 2),
        )


if len(sys.argv) > 3:
    print(json.dumps(measure(sys.argv[3], json.loads(sys.argv[4]), sys.argv[5])))
else:
    with tempfile.TemporaryDirectory() as tmp:
        with Library(tmp) as lib:
            anchor = build(lib)
        report = dict(
            platform=platform.platform(),
            cpu=platform.machine(),
            originals=n,
            repeat=repeat,
            bytes_per_png=len(fixture_png(marker="0000")),
            db=(Path(tmp) / "records.sqlite3").stat().st_size,
        )
        for name in ("search", "history", "similar", "explore", "swap"):
            with subprocess.Popen(
                [sys.executable, __file__, str(n), str(repeat), tmp, json.dumps(anchor), name],
                stdout=subprocess.PIPE,
                text=True,
            ) as process:
                result = json.loads(process.stdout.readline())
                if process.wait():
                    raise RuntimeError("测量失败")
            report[name] = result
            print(name, result, file=sys.stderr, flush=True)
        print(json.dumps(report))
