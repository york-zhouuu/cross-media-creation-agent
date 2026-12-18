"""Local extraction of a single version. No model, file-system path or URL from the caller."""

from ..records import ref
from .acoustics import acoustic
from .index import inputs, trait
from .language import concepts
from .visual import colors


def report(rows=(), state=None, detail=None):
    return dict(
        observations=list(rows), state=state or ("ready" if rows else "no_evidence"), detail=detail
    )


def extract(lib, target, *, detail=False):
    row, _ = inputs(lib, target)
    asset = lib._resolve(row["asset"]) if row["kind"] == "span" else row
    mime = asset.get("mime", "")
    if row["kind"] == "expression" and "sha256" in row:
        return report(state="unavailable", detail="语音可回听，转写需单独授权并配置本地服务")
    if row["kind"] == "expression" and row.get("author") == "codex":
        return report(
            [
                trait(
                    row["text"],
                    "retained_suggestion",
                    [{"quote": row["text"], "author": "codex"}],
                    producer="codex",
                )
            ]
        )
    if row.get("excerpt") or row.get("text") or mime == "text/plain":
        text = row.get("excerpt") or row.get("text") or lib.content(**ref(asset)).decode()
        return report(
            concepts(
                text,
                asset.get("author", "unknown"),
                kind=row["kind"],
                manual=row.get("manual", False),
                page=row.get("page"),
            )
        )
    if asset.get("source") == "link":
        return report(state="unavailable", detail="只有外部出处和标注，没有本地音轨")
    if mime == "audio/wav":
        if "at_ms" in row:
            return report(detail="单个时间点没有节奏范围，请另选一段")
        data = lib.content(**ref(asset))
        start = row.get("start_ms", 0)
        end = row.get("end_ms", asset["duration_ms"])
        rows, reason = acoustic(data, start, end)
        return report(rows, detail=reason)
    if mime.startswith("image/"):
        return report(colors(lib.content(**ref(asset)), mime, row.get("region"), detail=detail))
    if mime == "application/pdf":
        return report(detail="请指定 PDF 摘录，未对全篇生成解读")
    return report(state="unavailable", detail="缺少该类型的本地处理能力")
