"""Decode the selected P1 original locally. Keep every spatial observation in image coordinates."""

import colorsys
import re
import shutil
import subprocess
from collections import Counter

from .index import trait


def field(data, mime, region):
    """Crop before sampling. Use a local decoder restricted to the given still-image format."""
    tool = shutil.which("ffmpeg")
    if not tool:
        from .offline import PYTHON
        bundled = PYTHON.with_name("ffmpeg")
        if bundled.is_file():
            tool = str(bundled)
    if not tool:
        raise LookupError("本机未安装 FFmpeg，暂时不能取色")
    codec = {"image/png": "png", "image/jpeg": "mjpeg", "image/webp": "webp"}[mime]
    x, y, w, h = (region[k] for k in ("x", "y", "w", "h"))
    if not (
        all(type(v) in (float, int) and 0 <= v <= 1 for v in (x, y, w, h))
        and min(w, h) > 0
        and x + w <= 1.000001
        and y + h <= 1.000001
    ):
        raise ValueError("圈选必须在原图内")
    crop = f"crop='max(1,round(iw*{w}))':'max(1,round(ih*{h}))':'round(iw*{x})':'round(ih*{y})':exact=1"
    scale = "scale='min(iw,512)':'min(ih,512)':force_original_aspect_ratio=decrease:flags=neighbor"
    proc = subprocess.run(
        [
            tool,
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-threads",
            "1",
            "-max_pixels",
            "40000000",
            "-f",
            "image2pipe",
            "-c:v",
            codec,
            "-i",
            "pipe:0",
            "-frames:v",
            "1",
            "-vf",
            f"format=rgba,{crop},{scale}",
            "-pix_fmt",
            "rgba",
            "-c:v",
            "pam",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        input=data,
        capture_output=True,
        check=False,
        timeout=15,
    )
    header, _, pixels = proc.stdout.partition(b"ENDHDR\n")
    width = re.search(rb"WIDTH (\d+)", header)
    height = re.search(rb"HEIGHT (\d+)", header)
    if proc.returncode or not width or not height or not pixels or len(pixels) > 512 * 512 * 4:
        raise ValueError("图片无法解码或尺寸过大")
    w, h = int(width[1]), int(height[1])
    if len(pixels) != w * h * 4:
        raise ValueError("图像像素不完整")
    return pixels, w


def color_name(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(n / 255 for n in rgb))
    if v < 0.12:
        return "黑色"
    if s < 0.15:
        return "白色" if v > 0.88 else "灰色"
    for limit, label in (
        (15, "红色"),
        (42, "橙色"),
        (70, "黄色"),
        (160, "绿色"),
        (195, "青色"),
        (255, "蓝色"),
        (290, "紫色"),
        (345, "粉色"),
        (361, "红色"),
    ):
        if h * 360 < limit:
            return label


def colors(data, mime, region=None, *, detail=False):
    region = region or dict(x=0, y=0, w=1, h=1)
    pixels, width = field(data, mime, region)
    lit = [False] * width
    counts = Counter()
    representatives = {}
    dark = 0
    for i in range(0, len(pixels), 4):
        r, g, b, alpha = pixels[i : i + 4]
        if not alpha:
            continue
        dark += max(r, g, b) < 64
        if detail and alpha >= 128 and (299 * r + 587 * g + 114 * b) >= 180000:
            lit[(i // 4) % width] = True
        bucket = (r >> 4, g >> 4, b >> 4)
        counts[bucket] += 1
        representatives.setdefault(bucket, (r, g, b))
    n = sum(counts.values())
    if not n:
        return []
    evidence = [
        dict(
            region=region,
            coordinates="normalized_from_top_left",
            samples=n,
            sampling="nearest, max 512px, nontransparent",
            bucket_bits=4,
        )
    ]
    groups = {}
    for bucket, count in counts.most_common(5):
        rgb = representatives[bucket]
        groups.setdefault(color_name(rgb), []).append(
            dict(hex="#%02X%02X%02X" % rgb, count=count, share=round(count / n, 6))
        )
    out = [
        trait(
            name,
            "palette",
            evidence,
            value=dict(type="colors", unit="sRGB", basis="nontransparent_samples", values=values),
        )
        for name, values in groups.items()
    ]
    if detail:
        out.append(
            trait(
                "暗部占比",
                "dark_area",
                evidence,
                dimensions=["强弱"],
                value=dict(type="share", unit="ratio", basis="max_rgb_below_64", amount=dark / n),
            )
        )
        # Bright runs are a projection, not object detection. Positions are relative to this region.
        edges = [i for i, x in enumerate(lit + [False]) if x != (lit[i - 1] if i else False)]
        centers = [(a + b) / (2 * width) for a, b in zip(edges[::2], edges[1::2])]
        if 2 <= len(centers) <= 64:
            gaps = [round(b - a, 6) for a, b in zip(centers, centers[1:])]
            out.append(
                trait(
                    "亮区横向间距",
                    "bright_runs",
                    [dict(evidence[0], centers=centers, luma_min=180, alpha_min=128)],
                    dimensions=["疏密"],
                    value=dict(type="intervals", unit="width_ratio", basis="region_left", values=gaps),
                )
            )
    return out
