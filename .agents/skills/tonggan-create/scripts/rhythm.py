"""生成本地排列预览。仅处理选定的短 PCM WAV，绝不写 Ardot。"""
import argparse
import array
import json
import math
from pathlib import Path
import sys
import wave


def impulses(path, start, end, *, isolated_only=False):
    """针对合成打击声样例的读数，不能作为通用节拍检测器。"""
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end):
        raise ValueError("检查选段起止毫秒")
    with wave.open(path if hasattr(path, "read") else str(path), "rb") as wav:
        hz, channels = wav.getframerate(), wav.getnchannels()
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE" or channels not in (1, 2):
            raise ValueError("需要单声道或双声道 16 位 PCM WAV")
        if end * hz > wav.getnframes() * 1000:
            raise ValueError("选段超过文件长度")
        wav.setpos(math.ceil(start * hz / 1000))
        length = math.ceil(end * hz / 1000) - wav.tell()
        hop = max(1, round(hz / 100))
        points = []
        for i in range(0, length, hop):
            block = array.array("h", wav.readframes(min(hop, length - i)))
            if sys.byteorder != "little":
                block.byteswap()
            points.append(max(map(abs, block), default=0))
    # 样例采用 10 ms 窗口、相对峰值滞回和 120 ms 去抖。无可靠分隔就退回手动。
    peak = max(points, default=0)
    if peak < 655:
        return []
    if isolated_only and sum(v >= .12 * peak for v in points) > len(points) / 2:
        return []
    onsets, armed = [], True
    for i, value in enumerate(points):
        ms = round(i * hop * 1000 / hz)
        if value < .12 * peak:
            armed = True
        if armed and value > .32 * peak:
            armed = False
            if not onsets or ms - onsets[-1] > 120:
                onsets.append(ms)
    return onsets if 2 <= len(onsets) <= 20 else []


def preview(catalog, source, mode="audio"):
    rows = json.loads(catalog.read_text(encoding="utf8"))["items"]
    matches = [r for r in rows if r["id"] == source]
    if len(matches) != 1:
        raise ValueError("需要一条唯一的素材记录")
    item = matches[0]
    if item["type"] != "music" or not item.get("file"):
        raise ValueError("选本地音频，外链或文字不能当作音轨")
    base = catalog.resolve().parent
    path = (base / item["file"]).resolve()
    if base not in path.parents or not path.is_file():
        raise ValueError("找不到素材包内的音频")
    start, end = item["start_ms"], item["end_ms"]
    if mode == "audio":
        times = impulses(path, start, end)
        if not times:
            raise ValueError("缺少清晰分隔的声响。请试听、换段或自己指定疏密")
        positions = [(v - times[0]) / (times[-1] - times[0]) for v in times]
    elif mode in ("closer", "apart"):
        if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end):
            raise ValueError("检查选段起止毫秒")
        with wave.open(str(path), "rb") as wav:
            if end * wav.getframerate() > wav.getnframes() * 1000:
                raise ValueError("选段超过文件长度")
        times = []
        positions = [(1 - (1-i/5)**2 if mode == "closer" else (i/5)**2) for i in range(6)]
    else:
        raise ValueError("未知排列方式")
    return {"stage": "preview", "source": {"id": source, "version": item["version"],
            "start_ms": start, "end_ms": end}, "basis": "waveform" if times else "manual",
            "mode": mode, "onsets_ms_in_clip": times,
            "centers": [round(x, 6) for x in positions]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog", type=Path)
    p.add_argument("source")
    p.add_argument("--mode", choices=["audio", "closer", "apart"], default="audio")
    a = p.parse_args()
    try:
        print(json.dumps(preview(a.catalog, a.source, a.mode), ensure_ascii=False, indent=2))
    except (OSError, EOFError, TypeError, ValueError, KeyError, wave.Error) as err:
        p.exit(2, f"未生成预览：{err}\n")


if __name__ == "__main__":
    main()
