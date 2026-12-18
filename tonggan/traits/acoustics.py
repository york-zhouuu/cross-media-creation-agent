"""Use the same onset detector as the P0 preview, with an additional isolation check."""

import runpy
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from .index import trait


@lru_cache(maxsize=1)
def detector():
    script = Path(__file__).resolve().parents[2] / ".agents/skills/tonggan-create/scripts/rhythm.py"
    return runpy.run_path(str(script))["impulses"]


def direction(gaps):
    if len(gaps) < 2:
        return "离散声响"
    if all(a > b for a, b in zip(gaps, gaps[1:])):
        return "先疏后密"
    if all(a < b for a, b in zip(gaps, gaps[1:])):
        return "先密后疏"
    if len(set(gaps)) == 1:
        return "等间距"
    return "间距有变化"


def acoustic(data, start, end):
    evidence = [{"start_ms": start, "end_ms": end, "basis": "original"}]
    duration = trait(
        "时长",
        "wav",
        evidence,
        value=dict(type="duration", unit="ms", basis="selection", amount=end - start),
    )
    offsets = detector()(BytesIO(data), start, end, isolated_only=True)
    if not offsets:
        return [duration], "没有可靠分隔的声响，可试听、换段或手动设置疏密"
    gaps = [b - a for a, b in zip(offsets, offsets[1:])]
    onset = dict(evidence[0], onsets_ms_in_clip=offsets, window_ms=10)
    intervals = trait(
        direction(gaps),
        "impulses",
        [onset],
        dimensions=["疏密", "变化"],
        value=dict(type="intervals", unit="ms", basis="clip_start", values=gaps),
    )
    return [duration, intervals], None


def spacing(item):
    """Only relative preview coordinates, never object positions in an Ardot file."""
    times = item["evidence"][0]["onsets_ms_in_clip"]
    return dict(
        basis="waveform",
        unit="relative",
        centers=[round((t - times[0]) / (times[-1] - times[0]), 6) for t in times],
    )


def manual_spacing(mode):
    if mode not in ("closer", "apart"):
        raise ValueError("请选择先疏后密或先密后疏")
    return dict(
        basis="manual",
        unit="relative",
        mode=mode,
        centers=[round(1 - (1 - i / 5) ** 2 if mode == "closer" else (i / 5) ** 2, 6) for i in range(6)],
    )
