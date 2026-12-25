"""D2. Explicit provenance is a separate query from speculative comparisons."""

from collections import defaultdict

from ..records import ref
from ..traits.acoustics import direction
from .catalog import attribution, key, position, require
from .search import Filter, norm

OPPOSITE = {"先疏后密": "先密后疏", "向前": "向后", "向上": "向下"}
OPPOSITE.update({v: k for k, v in OPPOSITE.items()})


def history(view, start, check):
    paths = defaultdict(list)

    def add(other, kind, links=(), via=None, alignment=None):
        if not other or key(other) == key(start):
            return
        historical = not view.valid(other)
        if not check.test(view, other, historical):
            return
        edges = [dict(ref(s), role=s["role"], linked_at=s.get("linked_at")) for s in links]
        if any(e["role"] == "supplement" for e in edges):
            kind = "supplement"
        elif kind == "together" and any(not e["linked_at"] for e in edges):
            kind = "linked"
        reason = dict(kind=kind, edges=edges)
        if alignment:
            reason.update(alignment=ref(alignment))
        if via:
            reason.update(via=ref(via), quote=via.get("text", "")[:120], **attribution(via))
        paths[key(other)].append((other, reason, historical))

    if start.get("asset"):
        add(view.asset(start, True), "original")
    for child in view.children[key(start)]:
        add(child, "position")
    if start["kind"] == "expression":
        for link in start["sources"]:
            add(view.get(link, True), "source", [link])
    for note in view.notes[key(start)]:
        if not view.valid(note, True):
            continue
        first = next(s for s in note["sources"] if key(s) == key(start))
        add(note, "expression", [first])
        for link in note["sources"]:
            if key(link) != key(start):
                add(view.get(link, True), "together", [first, link], note)
    for edge in view.lib._current("alignment"):
        if key(start) in (key(edge["external"]), key(edge["local"])):
            for field in ("external", "local"):
                add(view.get(edge[field], True), "alignment", alignment=edge)

    result = []
    for k, entries in paths.items():
        other, _, historical = entries[0]
        reasons = [r for _, r, _ in entries]
        deps = [dict(ref(start), historical=not view.valid(start))]
        for r in reasons:
            if "via" in r:
                deps.append(dict(r["via"], pinned_sources=True))
        item = check.pin(
            view,
            other,
            reasons,
            dependencies=deps,
            historical=historical,
            alignments=[r["alignment"] for r in reasons if "alignment" in r],
            relation="history",
            standalone=not view.valid(other, historical),
        )
        newest = max((e.get("linked_at") or "" for r in reasons for e in r["edges"]), default="")
        priority = (min(len(r["edges"]) or 1 for r in reasons), other.get("author") != "child")
        result.append((priority, newest or other["created_at"], k, item))
    result.sort(key=lambda x: x[2])
    result.sort(key=lambda x: x[1], reverse=True)
    result.sort(key=lambda x: x[0])
    return [[x[-1]] for x in result]


def features(view, row, axis):
    for src in view.sources(row):
        for t in view.traits(src):
            method = t["method"]
            if method in ("wav", "transcription", "dark_area", "retained_suggestion"):
                continue
            dims = set(t["dimensions"])
            if method == "palette":
                dims.add("颜色")
            if axis and axis not in dims:
                continue
            label = t["label"]
            fact = dict(
                source=ref(src),
                trait=ref(t),
                label=label,
                method=method,
                position=position(src),
                dimensions=sorted(dims),
            )
            if method in ("bright_runs", "impulses"):
                gaps = t["value"]["values"]
                label = direction(gaps)
                fact.update(value=t["value"], direction=label)
                if label not in OPPOSITE:
                    label = None
            yield label, fact


def compare(view, start, relation, axis, check, anchor_reason):
    if anchor_reason:
        reasons = [b for _, b in features(view, start, axis) if b["trait"] == anchor_reason]
        require(reasons, "起点的依据已变化，请重新选择")
        if not axis:
            dims = reasons[0]["dimensions"]
            require(len(dims) == 1, "请选择比较维度")
            axis = dims[0]
    left = list(features(view, start, axis))
    if anchor_reason:
        left = [x for x in left if x[1]["trait"] == anchor_reason]
    require(not conflict(left), "起点有相反的判断，请指定其中一条依据")
    if not left:
        return []
    view.check_images(view.rows.values())
    candidates = []
    for other in view.rows.values():
        if not view.valid(other) or key(view.asset(other)) == key(view.asset(start)):
            continue
        if view.excerpt_only(other) or not check.test(view, other):
            continue
        if other.get("sources") and not other.get("association"):
            continue
        right = list(features(view, other, axis))
        if conflict(right):
            continue
        matches = []
        for a, x in left:
            for b, y in right:
                shared = set(x["dimensions"]) & set(y["dimensions"])
                opposite = a in OPPOSITE and OPPOSITE[a] == b
                if relation == "contrast":
                    if not opposite or not shared:
                        continue
                    grade = 0
                elif a and b and norm(a) == norm(b):
                    grade = 0 if a in OPPOSITE else 1
                elif shared and not opposite:
                    grade = 2
                else:
                    continue
                matches.append(
                    (
                        grade,
                        dict(
                            kind="compare_only" if grade == 2 else relation,
                            left=x,
                            right=y,
                            axes=sorted(shared),
                        ),
                    )
                )
        if not matches:
            continue
        best = min(g for g, _ in matches)
        reasons = [r for g, r in matches if g == best]
        pins = [r[side]["trait"] for r in reasons for side in ("left", "right")]
        item = check.pin(
            view,
            other,
            reasons[:3],
            dependencies=[ref(start)],
            evidence=pins[:6],
            relation=reasons[0]["kind"],
        )
        candidates.append(
            (
                best,
                -len({key(p) for p in pins}),
                -int(other["id"] in view.favs),
                -check.date(view.asset(other), other).timestamp(),
                other.get("start_ms", 0),
                key(other),
                key(view.asset(other)),
                item,
            )
        )
    groups = {}
    for *_, asset, item in sorted(candidates):
        groups.setdefault(asset, []).append(item)
    return list(groups.values())


def conflict(features):
    labels = {a for a, _ in features if a}
    return any(OPPOSITE.get(a) in labels for a in labels)


def related(view, anchor, opts, now):
    relation = opts.get("relation", "history")
    require(relation in ("history", "similar", "contrast"))
    check = Filter(opts.get("filters", {}), now)
    start = view.get(anchor["target"], anchor.get("historical", False))
    require(view.usable(anchor), "起点不可用，请重新选择")
    if relation == "history":
        rows = history(view, start, check)
    else:
        require(view.valid(start), "请确认当前版本后再比较")
        rows = compare(view, start, relation, opts.get("axis"), check, opts.get("anchor_reason"))
    return rows, dict(relation=relation, axis=opts.get("axis"), filters=check.f)
