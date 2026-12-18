"""Bounded, literal-first text processing. No remote requests, sentiment or author guessing."""

import re
from collections import Counter

from .index import trait

# A small set of transparent paraphrases; quoted phrases and repetitions are open vocabulary.
RULES = (
    (r"往后跑|向后跑|朝后跑|后退|倒退", "向后", "方向"),
    (r"往前|向前|前进", "向前", "方向"),
    (r"往上|向上|升起|上升", "向上", "方向"),
    (r"往下|向下|落下|降落", "向下", "方向"),
    (r"奔跑|跑步|在跑|往后跑|跑起来", "奔跑", "变化"),
    (r"往[前后上下]跑|移动|流动|滑过|驶过|飘动|掠过|飞过|奔跑", "移动感", "变化"),
    (r"越来?越密|越来越近|挨得更近", "先疏后密", "疏密"),
    (r"越来?越疏|慢慢散开|越来越远", "先密后疏", "疏密"),
    (r"停顿|沉默|静下来", "停顿", "留白"),
)
OBJECT = re.compile(
    r"路灯|街灯|灯光|光点|星星|雨滴|雨点|下雨|夜路|蓝窗|窗户|车窗|海浪|玻璃|月亮|落叶|湖面|小船"
)
IMAGE = re.compile(r"(?:仿佛|好像|像是|像)([^。！？、，,.!?\n]{1,32})")
TOKENS = re.compile(r"[a-zA-Z]+|[\u3400-\u9fff]+")
QUOTED = re.compile(r"[“「《‘]([^”」》’\n]{1,60})[”」》’]")


def concepts(text, author, *, kind, manual=False, transcript=False, page=None):
    items = {}

    def add(label, start, end, role, dimensions=()):
        label = label.strip()
        if not label or len(label) > 80 or len(items) >= 48 and label not in items:
            return
        # Preserve the exact span, including code-point offsets in the input excerpt.
        evidence = dict(
            quote=text[start:end],
            start=start,
            end=end,
            basis="input_codepoints",
            author=author,
            role=role,
            input=kind,
            manual=manual,
            transcript=transcript,
        )
        if page is not None:
            evidence["page"] = page
        prev = items.setdefault(label, trait(label, "text_rules", [evidence], dimensions=dimensions))
        if evidence not in prev["evidence"] and len(prev["evidence"]) < 8:
            prev["evidence"].append(evidence)
        prev["dimensions"] = list(dict.fromkeys([*prev["dimensions"], *dimensions]))

    for pattern, label, dimension in RULES:
        for m in re.finditer(pattern, text):
            if not re.search(r"没有|不再|不像|并非|不是|不$", text[max(0, m.start() - 2) : m.start()]):
                add(label, *m.span(), "paraphrase", [dimension])
    for m in OBJECT.finditer(text):
        add(m.group(), *m.span(), "object")
    for pattern, role in ((IMAGE, "image"), (QUOTED, "quoted")):
        for m in pattern.finditer(text):
            if "不像" not in text[max(0, m.start() - 1) : m.start() + 1]:
                add(m[1], *m.span(1), role)
    # Repeated words or CJK runs, including unfamiliar words, need no predeclared category.
    tokens = list(TOKENS.finditer(text))
    counts = Counter(m[0].casefold() for m in tokens)
    for m in tokens:
        if counts[m[0].casefold()] > 1:
            add(m[0], *m.span(), "repetition", ["重复"])
        elif m[0].isascii() and len(m[0]) > 2:
            add(m[0], *m.span(), "word")
    for m in re.finditer(r"([\u3400-\u9fff]{1,6})\1+", text):
        add(m[1], *m.span(), "repetition", ["重复"])
    if len(text.strip()) <= 60:
        add(text.strip(), 0, len(text), "wording")
    return list(items.values())
