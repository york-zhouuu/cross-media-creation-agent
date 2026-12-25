"""D1. Codex may supply explicit terms and hard constraints. Raw text has a bounded parser."""

from datetime import datetime, timedelta
import re
import unicodedata

from ..records import parse_timestamp, ref
from ..traits.language import negated
from .catalog import key, medium, mode, pick, require


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


ALIASES = {"速度感": ["移动感"], "越挨越近": ["先疏后密"], "快下雨": ["要下雨", "下雨"]}
HOURS = "零一二三四五六七八九十"
CLOCK = re.compile(r"(上午|下午|晚上|早上|凌晨)(十一|[一二三四五六七八九十两]|1[01]|[1-9])点")
FILTERS = {
    "media",
    "source",
    "place",
    "time",
    "requires",
    "favorites_only",
    "exclude",
    "exclude_terms",
    "include_full_text",
    "expressions_only",
    "links",
}


def hour(m):
    h = m[2]
    n = int(h) if h.isdigit() else 11 if h == "十一" else HOURS.index(h.replace("两", "二"))
    return n + (12 if m[1] in ("下午", "晚上") else 0)


def variants(word):
    out = [word, *ALIASES.get(word, [])]
    m = CLOCK.fullmatch(word)
    if m:
        n = hour(m)
        out.extend(
            [
                f"{m[1]}{n % 12}点",
                m[1] + (HOURS[n % 12] if n % 12 < 11 else "十一") + "点",
                f"{n:02d}:00",
            ]
        )
    return list(dict.fromkeys(out))


def parse(query, terms, filters, required, all_terms):
    text = re.sub(r"^(?:帮我|我想)?(?:找找|找到|找出|找|搜索|搜|看看)?(?:一张|那张)?", "", query.strip())
    quotes = re.findall(r'["“「]([^"”」]+)["”」]', text)
    if "逐字" in text and not quotes:
        quotes = [text.split("逐字")[-1].removeprefix("查").strip()]

    def constrain(name, value):
        if name in filters and filters[name] != value:
            require(
                name in ("media", "place", "source") and many(filters[name]) == many(value),
                "原句和指定的筛选条件有冲突，请核对",
            )
        filters[name] = value

    if text:
        text = re.sub(r'["“「][^"”」]+["”」]', "", text).replace("逐字", "")
        if "只看收藏" in text:
            constrain("favorites_only", True)
            text = text.replace("只看收藏", "")
        if "通感相机" in text:
            constrain("source", "camera")
            text = re.sub("用?通感相机", "", text)
        if "取色" in text:
            filters.setdefault("requires", []).append("palette")
            text = re.sub(r"(?:能|可以|可)?取色的?(?:素材|材料)?", "", text)
        if "都要" in text:
            all_terms = True
            text = text.replace("都要", "")
        period = re.search(r"上周|本周|这周|昨天|今天", text)
        field = next(
            (
                f
                for w, f in (
                    ("拍", "captured_at"),
                    ("录的", "captured_at"),
                    ("手机收下", "collected_at"),
                    ("入库", "created_at"),
                    ("导入", "created_at"),
                    ("收下", "created_at"),
                )
                if w in text
            ),
            None,
        )
        if period:
            if not field and "time" not in filters:
                raise ValueError("请说明是拍摄、手机收下还是电脑入库的时间")
            constrain(
                "time",
                dict(
                    field=field or filters["time"]["field"],
                    period={
                        "上周": "last_week",
                        "本周": "this_week",
                        "这周": "this_week",
                        "昨天": "yesterday",
                        "今天": "today",
                    }[period[0]],
                ),
            )
            text = text.replace(period[0], "", 1)
        m = CLOCK.search(text)
        if m and "拍" in text[m.end() :] and not re.search("说过|说到|提到", text):
            require("左右" not in text, "请指定可接受的时间范围")
            filters.setdefault("time", dict(field="captured_at"))["clock"] = f"{hour(m):02d}:00"
            text = text.replace(m[0], "")
        place = re.search(r"在([^，、。]{1,32}?)(?=拍|录的)", text)
        if place:
            constrain("place", place[1])
            text = text.replace(place[0], "")
        if "拍" in text or re.search(r"(照片|画面|图片|截图)$", text):
            constrain("media", ["image"])
        for ending, group in (("声音", "sound"), ("音乐", "sound"), ("文字", "text")):
            if text.endswith(ending) and (filters or text.endswith("的" + ending)):
                constrain("media", [group])
                text = text[: -len(ending)]
        text = re.sub(r"(手机收下|电脑入库|入库|导入|收下|拍摄|拍|录|说过|说到|提到)的?", "", text)
        text = re.sub(r"(?:的?(?:那|一)?张?)?(?:照片|图片|画面|截图)$", "", text)
        text = re.sub(r"的?那张$", "", text)
        text = text.replace("看似静止但有移动感", "静止、移动感").replace("快下雨的傍晚", "快下雨、傍晚")
        text = text.replace("有移动感的", "移动感、").replace("有移动感", "移动感")
        if terms is None:
            terms = [
                x.strip("的，。！？ ") for x in re.split("[、，, ]+", text) if x.strip("的，。！？ ")
            ]
    words = list(dict.fromkeys(norm(x) for x in [*(terms or []), *quotes, *required] if norm(x)))
    return words, set(map(norm, quotes)), set(words if all_terms else map(norm, required + quotes))


def window(t, now):
    require(
        set(t) <= {"field", "period", "from", "to", "clock"}
        and t.get("field") in ("captured_at", "collected_at", "created_at", "expressed_at"),
        "请指定拍摄、手机收下、电脑入库或表达时间",
    )
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if t.get("period"):
        require("from" not in t and "to" not in t)
        p = t["period"]
        require(p in ("last_week", "this_week", "today", "yesterday"), "请指定有效的日期范围")
        if p.endswith("week"):
            start -= timedelta(days=start.weekday() + (7 if p == "last_week" else 0))
            end = start + timedelta(days=7)
        else:
            start -= timedelta(days=int(p == "yesterday"))
            end = start + timedelta(days=1)
        t.update({"from": start.isoformat(), "to": end.isoformat()})
    for side in ("from", "to"):
        if side in t:
            t[side] = local(t[side], now).isoformat()
    if "clock" in t:
        datetime.strptime(t["clock"], "%H:%M")
    require(
        len(t) > 1
        and ("from" not in t or "to" not in t or parse_timestamp(t["from"]) < parse_timestamp(t["to"])),
        "请核对时间范围",
    )


def local(stamp, now):
    dt = parse_timestamp(stamp)
    return dt.astimezone(now.tzinfo) if dt.tzinfo else dt.replace(tzinfo=now.tzinfo)


def many(x):
    return [x] if isinstance(x, str) else x or []


class Filter:
    def __init__(self, filters, now):
        self.f, self.now = filters, now
        require(not filters.keys() - FILTERS, "有未识别的限制，请重新说明")
        if "time" in filters:
            window(filters["time"], now)

    def test(self, view, row, hist=False):
        f = self.f
        if not view.readable(row, hist):
            return False
        a = view.asset(row, hist)
        if f.get("expressions_only") and row["kind"] != "expression":
            return False
        if f.get("media") and not {medium(a), mode(a)}.intersection(many(f["media"])):
            return False
        if f.get("source") and a.get("source") not in many(f["source"]):
            return False
        if f.get("favorites_only") and row["id"] not in view.favs:
            return False
        if f.get("place") and not any(
            norm(v) in norm(a.get("location") or "") for v in many(f["place"])
        ):
            return False
        if any(t in [ref(row), ref(a)] for t in f.get("exclude", [])):
            return False
        if f.get("requires") and not set(f["requires"]) <= set(
            view.caps(row, hist, f.get("include_full_text"))
        ):
            return False
        if "time" in f:
            t = f["time"]
            stamp = self.date(a, row)
            if (
                not stamp
                or ("from" in t and stamp < parse_timestamp(t["from"]))
                or ("to" in t and stamp >= parse_timestamp(t["to"]))
                or ("clock" in t and stamp.strftime("%H:%M") != t["clock"])
            ):
                return False
        if f.get("exclude_terms"):
            for _, s, *_ in fields(view, row, f.get("include_full_text"), hist):
                if any(norm(w) in norm(s) for w in f["exclude_terms"]):
                    return False
        return True

    def date(self, a, row):
        field = self.f.get("time", {}).get("field", "created_at")
        if field == "expressed_at":
            if row["kind"] != "expression":
                return None
            field = "created_at"
        return local(a[field], self.now) if a.get(field) else None

    def pin(self, view, row, reasons, **kwargs):
        f = self.f
        return pick(
            row,
            reasons,
            requires=f.get("requires", []),
            full=f.get("include_full_text", False),
            favorite=view.favs.get(row["id"]) if f.get("favorites_only") else None,
            **kwargs,
        )


def fields(view, row, full=False, hist=False):
    a = view.asset(row, hist)
    for name in ("title", "location", "url"):
        if a.get(name):
            yield name, a[name], a, None, 3
    for src in [row] if hist else view.sources(row):
        text = view.text(src, full)
        if text:
            yield "original", text, src, None, 4 if src.get("author") == "child" else 3
        if hist:
            continue
        for t in view.traits(src, full):
            transcript = t["method"] == "transcription"
            kind = (
                ("correction" if t["producer"] == "child" else "transcript") if transcript else "trait"
            )
            yield kind, t["label"], src, t, 4 if t["producer"] == "child" else 2
            if not transcript:
                for dim in t["dimensions"]:
                    yield "dimension", dim, src, t, 1


def literal_range(s, word):
    offset = norm(s).find(word)
    if offset < 0:
        return None
    if len(s) == len(norm(s)) and norm(s[offset : offset + len(word)]) == word:
        return offset, offset + len(word)
    offsets = [i for i, c in enumerate(s) for _ in norm(c)]
    if len(offsets) < offset + len(word):
        return None
    return offsets[offset], offsets[offset + len(word) - 1] + 1


def evidence(view, row, words, quotes, full, hist):
    found = {}
    for kind, s, src, t, rank in fields(view, row, full, hist):
        for word in words:
            if word in quotes and kind in ("trait", "dimension"):
                continue
            for v in [word] if word in quotes else variants(word):
                offset = 0
                while True:
                    offsets = literal_range(s[offset:], v)
                    if offsets is None:
                        break
                    i, j = offsets[0] + offset, offsets[1] + offset
                    negative = negated(s, i) or (
                        word in quotes and bool(re.search("没有|不是|没在", s[i:j]))
                    )
                    if not negative or word in quotes:
                        break
                    offset = j
                if offsets is None:
                    continue
                if (
                    word not in quotes
                    and view.lib.traits_enabled
                    and any(view.index.state(ref(src), w) != "current" for w in {v, word})
                ):
                    continue
                score = (rank if v == word else 1, key(src) == key(row) or src["kind"] == "expression")
                if word in found and score <= found[word][0]:
                    continue
                r = dict(kind=kind, term=word, source=ref(src), quote=s[i:j][:160], start=i, end=j)
                if v != word:
                    r["rewrite"] = v
                if negative:
                    r["negated"] = True
                if t:
                    r.update(
                        trait=ref(t),
                        method=t["method"],
                        producer=t["producer"],
                        derived_from=t["derived_from"],
                        label=t["label"][:160],
                    )
                    e = t["evidence"][0]
                    if kind in ("trait", "dimension") and e.get("quote"):
                        r.update(quote=e["quote"][:160], start=e.get("start"), end=e.get("end"))
                    if e.get("transcript"):
                        r["input"] = "transcript"
                found[word] = score, r
    return found


def search(view, opts, now):
    f = opts.setdefault("filters", {})
    query = opts.get("query", "")
    words, quotes, must = parse(query, opts.get("terms"), f, opts.get("must", []), opts.get("all_terms"))
    check = Filter(f, now)
    full = f.get("include_full_text", False)
    direct = opts.get("direct")
    require(
        words or direct or any(v for k, v in f.items() if k != "include_full_text"),
        "请说一个词、时间、地点或用途，也可以选择随便看看",
    )
    applied = dict(
        query=query,
        terms=words,
        required=sorted(must),
        filters=f,
        rewrites={w: variants(w)[1:] for w in words if len(variants(w)) > 1 and w not in quotes},
    )
    rows = [view.get(direct, True)] if direct else view.rows.values()
    if not direct:
        view.check_images(rows)
    candidates = []
    for row in rows:
        hist = bool(direct and row and not view.valid(row))
        if not check.test(view, row, hist):
            continue
        if (
            not direct
            and row.get("sources")
            and not row.get("association")
            and not f.get("expressions_only")
            and f.get("time", {}).get("field") != "expressed_at"
            and "expression" not in many(f.get("media"))
            and not f.get("favorites_only")
            and view.valid(row)
            and any(s["kind"] in ("asset", "span") for s in row["sources"])
        ):
            continue
        if view.excerpt_only(row) and not full and not direct and not f.get("links"):
            continue
        found = evidence(view, row, words, quotes, full, hist) if words else {}
        if not must <= found.keys() or (words and not found):
            continue
        missing = [w for w in words if w not in found]
        reasons = [r for _, r in found.values()]
        deps = [r["source"] for r in reasons if r["source"] != ref(row)]
        pins = [r["trait"] for r in reasons if "trait" in r]
        a = view.asset(row, hist)
        stamp = check.date(a, row)
        for name in ("place", "time", "source", "media", "requires", "favorites_only"):
            if name in f:
                r = dict(kind="filter", field=name, source=ref(a), value=f[name])
                if name == "time":
                    field = f[name]["field"]
                    r.update(
                        local_time=stamp.isoformat(),
                        assumed_local=parse_timestamp(
                            a["created_at" if field == "expressed_at" else field]
                        ).tzinfo
                        is None,
                    )
                reasons.append(r)
        item = check.pin(
            view,
            row,
            reasons,
            historical=hist,
            standalone=not view.valid(row, hist),
            match="partial" if missing else "full",
            matched_terms=list(found),
            missing_terms=missing,
            dependencies=deps if not hist else [],
            evidence=pins,
            full_only=mode(a) == "article" and a == row,
            link_only=view.excerpt_only(row) and not full,
        )
        exact = any(score[1] for score, _ in found.values())
        inherited = bool(found and not exact)
        # Title-only matches start at the original. Equal local matches prefer saved ranges.
        marked = mode(a) == "qq" and "at_ms" in row and row["id"] in view.favs
        local_hit = exact or marked or not inherited and not words
        rank = (
            len(missing),
            -sum(score[0] for score, _ in found.values()),
            -int(local_hit),
            -int(marked or not inherited and row["kind"] == "span" and row["id"] in view.favs),
            -stamp.timestamp() if stamp else 0,
            key(row),
        )
        candidates.append((rank, key(a), item))
    groups = {}
    for _, k, item in sorted(candidates):
        groups.setdefault(k, []).append(item)
    return list(groups.values()), applied
