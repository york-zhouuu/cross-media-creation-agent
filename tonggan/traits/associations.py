"""No precomputed pairs. A mix is a session-local explanation, not a work-use event."""

from ..records import ref, required
from .feedback import commit
from .index import inputs, signature
from .observe import examine


def describe(lib, target, current=True):
    row, _ = inputs(lib, target, current)
    asset = lib._resolve(row["asset"]) if row["kind"] == "span" else row
    # Expose only the selected portion, never the whole article behind a quote.
    title = row.get("excerpt") or row.get("text") or asset.get("title") or "未命名素材"
    return dict(
        target=target,
        title=title[:120],
        kind=row["kind"],
        author=row.get("author", asset.get("author")),
        position={k: row[k] for k in ("start_ms", "end_ms", "at_ms", "region", "page") if k in row},
        **lib._availability(asset),
    )


def hints(style, contributions):
    # These are prompts for the child to explore. A comparison never establishes new facts.
    if style == "together":
        return None
    a, b = contributions[:2]
    labels = [x["labels"] for x in contributions]
    if style == "similar":
        common = set(labels[0]).intersection(*map(set, labels[1:]))
        if common:
            return "它们都出现了“" + sorted(common)[0] + "”。你觉得像在哪里？"
        axes = set(a["dimensions"]).intersection(*(set(x["dimensions"]) for x in contributions[1:]))
        if axes:
            return "试着从“" + sorted(axes)[0] + "”看一看，它们的变化像吗？"
        return None
    if style == "contrast":
        if not all(labels):
            return None
        return "把“" + a["labels"][0] + "”和“" + b["labels"][0] + "”放在一起，哪里最不一样？"
    if style == "transfer":
        rhythm = next((c for c in contributions if c.get("rhythm")), None)
        if not rhythm:
            return None
        other = next(c for c in contributions if c is not rhythm)
        return "如果把“" + rhythm["rhythm"] + "”的声音间隔，变成“" + other["title"] + "”里的距离呢？"
    if style == "imagine":
        names = "、".join("“" + part["title"] + "”" for part in contributions)
        return "把" + names + "放到同一个故事里，接下来会发生什么？"
    return None


def combine(session, targets, style="together", intent="", previous=None, locked=(), suggestion=None):
    if style not in ("together", "similar", "contrast", "transfer", "imagine"):
        raise ValueError("不支持的交叉方式")
    ids = {t["id"] for t in targets}
    if len(ids) != len(targets) or len(ids) < 2:
        raise ValueError("请选两件或更多不同的内容")
    if locked and not previous:
        raise ValueError("请指定上次的搭配")
    if previous:
        old = session._ticket("mix", previous)
        if "guard" in session.pending[previous]:
            raise ValueError("请在发现页更换搭档并重新选择")
        if not all(item in targets and item in old["targets"] for item in locked):
            raise ValueError("锁定的素材或版本已变化")
    if suggestion is not None and style != "imagine":
        raise ValueError("只有明确要求想象提示时才可提交联想")
    contributions = [describe(session.lib, t) for t in targets]
    if style != "together":
        for c in contributions:
            report = examine(session.index, c["target"], intent=intent, stage="intersection")
            items = report["traits"]
            c.update(
                observation=report["context"]["question"],
                traits=[ref(i) for i in items],
                labels=[i["label"] for i in items if i["label"] != "时长"],
                dimensions=sorted({k for i in items for k in i["dimensions"]}),
                rhythm=next((i["label"] for i in items if i["method"] == "impulses"), None),
            )
    hint = required(suggestion) if suggestion is not None else hints(style, contributions)
    if hint and any(session.index.state(t, hint) != "current" for t in targets):
        hint = None
    doc = dict(
        targets=targets,
        contributions=contributions,
        style=style,
        intent=intent,
        hint=hint,
        producer="codex" if suggestion is not None else ("algorithm" if hint else None),
        scope="session",
        stage="intersection",
        saved=False,
    )
    if previous:
        del session.pending[previous]
    return dict(doc, mix_id=session._remember("mix", doc))


def retain(session, mix_id, operation, confirmed, text=None):
    if confirmed is not True:
        raise ValueError("请先明确是否要收下这条联想")
    mix = session._ticket("mix", mix_id)
    lib = session.lib
    guard = session.pending[mix_id].get('guard')
    if guard:
        guard()
    targets = mix["targets"]
    for target in targets:
        inputs(lib, target, current=False)
    hint = mix["hint"]
    quote = required(text if text is not None else hint)
    # Quoting a suggestion verbatim keeps the original attribution.
    rewritten = text is not None and (not hint or text.strip() != hint.strip())

    def write(at):
        if guard:
            guard()
        for target in targets:
            inputs(lib, target)
        deps = []
        for contribution in mix["contributions"]:
            for key in contribution.get("traits", []):
                if session.index.read(key)["state"] != "current":
                    raise ValueError("依据发生了变化，请重新查看搭配")
                deps.append(key)
        origin = dict(
            proposed_by=mix["producer"],
            style=mix["style"],
            derived_from=deps,
            rewritten_by="child" if rewritten and hint else None,
        )
        if hint:
            origin["proposal_fingerprint"] = signature(hint)
        links = lib._links(targets, at, "original")
        row = lib._put(
            "expression",
            dict(
                text=quote, author="child" if rewritten else "codex", sources=links, association=origin
            ),
            at,
        )
        lib._toggle(row["id"], True, at)
        return dict(record=ref(row), author=row["author"], saved=True)

    return commit(lib, operation, ["association", mix_id, targets, quote], write)
