"""D3. Draw a medium, an original, then a range. The RNG is supplied by the host."""

from collections import defaultdict
from dataclasses import dataclass, field

from .catalog import key, medium, pick, require
from .search import Filter


def origin(view, item):
    row = view.get(item["target"], item.get("historical", False))
    return view.asset(row, True)["id"]


@dataclass
class Round:
    eligible: dict
    condition: Filter
    count: int
    cross: bool
    seen: set = field(default_factory=set)

    @property
    def filters(self):
        return self.condition.f

    @classmethod
    def start(cls, view, opts, now, count):
        f = Filter(dict(opts.get("filters", {}), favorites_only=True), now)
        view.check_images(r for r in view.rows.values() if r["id"] in view.favs)
        pool = {}
        for row in view.rows.values():
            if row["id"] not in view.favs or not f.test(view, row) or not view.valid(row):
                continue
            a = view.asset(row)
            if a.get("source") == "link" and not f.f.get("links"):
                continue
            pool[key(row)] = view.favs[row["id"]]
        return cls(pool, f, count, opts.get("cross_media", False))

    def draw(self, view, current, locked, choose, *, media=None, avoid=(), single=False):
        fixed = current[locked] if locked is not None else None
        if any(not view.usable(item) for item in current):
            return "changed", current
        fixed_id = origin(view, fixed) if fixed else None
        buckets = defaultdict(lambda: defaultdict(list))
        for k, version in sorted(self.eligible.items()):
            row = view.rows.get(k)
            if (
                view.favs.get(k[0]) != version
                or not view.valid(row)
                or not self.condition.test(view, row)
            ):
                continue
            a = view.asset(row)
            m = medium(a)
            if a["id"] == fixed_id or a["id"] in self.seen or (media and m not in media):
                continue
            buckets[m][a["id"]].append(row)
        needed = self.count - int(bool(fixed))
        require(needed in (1, 2), "请先解锁或选择要换的位置")
        prior = medium(view.asset(view.get(fixed["target"]))) if fixed else None

        def available():
            kinds = sorted(m for m, rows in buckets.items() if rows)
            return [m for m in kinds if m != prior] or ([] if self.cross and prior else kinds)

        if self.cross and self.count == 2 and not fixed and len(buckets) < 2:
            return "cross_media_unavailable", current
        if not available():
            return ("exhausted" if current or self.seen else "empty"), current
        if avoid and not any(i not in avoid for m in available() for i in buckets[m]):
            return "exhausted", current
        remaining = sum(len(rows) for rows in buckets.values())
        if single:
            require(remaining == 1 and not fixed, "请重新查看剩余素材")
            needed = 1
        if remaining < needed and current:
            return "one_left", current
        items = [fixed] if fixed else []
        for _ in range(min(needed, remaining)):
            kinds = available()
            if not kinds:
                break
            fresh = [m for m in kinds if any(i not in avoid for i in buckets[m])]
            prior = choose(fresh or kinds)
            choices = buckets[prior]
            ids = [i for i in choices if i not in avoid] or list(choices)
            ident = choose(ids)
            row = choose(choices.pop(ident))
            items.append(
                pick(
                    row,
                    [dict(kind="random", medium=prior)],
                    favorite=self.eligible[key(row)],
                    requires=self.filters.get("requires", []),
                )
            )
        if locked == 1:
            items.reverse()
        self.seen.update(origin(view, i) for i in items)
        if len(items) < self.count:
            return "single", items
        if len(items) == 2 and len({medium(view.asset(view.get(i["target"]))) for i in items}) == 1:
            return "same_medium", items
        return "ok", items
