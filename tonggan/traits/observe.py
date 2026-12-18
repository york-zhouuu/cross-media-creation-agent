"""Re-examine a source for a task. Persist only measurements which stand on their own."""

from ..records import ref
from .acoustics import acoustic, manual_spacing, spacing
from .index import inputs, signature
from .visual import colors


def prompt(intent, mime, methods):
    if mime.startswith("image/"):
        if any(w in intent for w in ("赶", "急", "跑", "速度", "节奏", "距离")):
            return (
                "从左到右看看亮处之间的距离，哪一段最挤？"
                if "bright_runs" in methods
                else "沿着画面走一遍，哪里适合让脚步加快？"
            )
        if any(w in intent for w in ("安静", "等待", "等人", "孤独", "留白")):
            return "找一处你想留空的地方。让旁边的东西等一会儿，会怎么样？"
        if any(w in intent for w in ("颜色", "裙子", "色彩", "配色")):
            return "选一块颜色，再看看它旁边最少见的颜色。"
        return "换个方向看，哪一处细节会先被注意到？"
    if mime == "audio/wav":
        return "听听相邻声响之间的停顿，哪一下最值得留下？"
    return "把原句慢慢读一遍，哪个词会让你停下来？"


def preview(rows, manual=None):
    values = [r for r in rows if r["value"] and r["state"] == "current"]
    plan = (
        manual_spacing(manual)
        if manual
        else next((spacing(r) for r in values if r["method"] == "impulses"), None)
    )
    return dict(
        stage="preview",
        spacing=plan,
        measurements=[
            dict(trait=ref(r), value=r["value"], sources=r["sources"], method=r["method"])
            for r in values
        ],
        writes_artwork=False,
    )


def temporary_sound(sound, ticket, intent, manual):
    if not sound or set(ticket) != {"request_id", "selection_id"}:
        raise ValueError("需要当前任务的临时选择")
    state = sound._lookup(**ticket)
    info = state["info"]
    s = info.get("selection", {})
    if info["state"] != "confirmed" or s.get("action") != "use":
        raise ValueError("本次没有临时选段")
    for target in state["checks"]:
        sound.lib._resolve(target, editing=True)
    results, reason = acoustic(state["data"], s["start_ms"], s["end_ms"])
    plan = (
        manual_spacing(manual)
        if manual
        else next((spacing(r) for r in results if r["method"] == "impulses"), None)
    )
    return dict(
        scope="session",
        stage="use",
        selection=s,
        intent=intent,
        observations=results,
        spacing=plan,
        detail=reason,
        writes_artwork=False,
    )


def examine(index, target, intent="", region=None, manual=None, stage="use"):
    lib = index.lib
    row, _ = inputs(lib, target)
    asset = lib._resolve(row["asset"]) if row["kind"] == "span" else row
    mime = asset.get("mime", "")
    if manual and not (mime == "audio/wav" or asset.get("source") == "link"):
        raise ValueError("手动疏密仅适用于声音预览")
    if region is not None:
        if not mime.startswith("image/") or set(region) != {"x", "y", "w", "h"}:
            raise ValueError("请指定图片上的矩形范围")
        if row.get("region") and region != row["region"]:
            raise ValueError("不能改变已选区域，请在原图上指定新范围")
    status = index.ensure(target, stage)
    if mime.startswith("image/"):
        area = region or row.get("region")
        try:
            extra = colors(lib.content(**ref(asset)), mime, area, detail=True)
            if area == row.get("region"):
                extra = [r for r in extra if r["method"] != "palette"]
            with lib.db:
                lib.db.execute("BEGIN IMMEDIATE")
                index.publish(
                    target, extra, stage=stage, family="detail-" + signature(area), replace=True
                )
        except (LookupError, ValueError, OSError) as error:
            status = dict(state="unavailable", detail=str(error))
    rows = index.visible(target)
    if mime.startswith("image/"):
        wanted = area or {"x": 0, "y": 0, "w": 1, "h": 1}
        rows = [r for r in rows if r["evidence"][0].get("region", wanted) == wanted]
    return dict(
        scope="session",
        stage=stage,
        target=target,
        job=status,
        traits=rows,
        context=dict(
            intent=intent, question=prompt(intent, mime, {r["method"] for r in rows}) if intent else None
        ),
        preview=preview(rows, manual),
    )
