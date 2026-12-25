"""Per-process D0 navigation, retry receipts and short-lived D4 selections."""

import secrets
import time
from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime

from ..records import required
from ..traits.index import signature
from ..traits.session import TraitSession
from .catalog import pick, require, snapshot
from .explore import Round, origin
from .relations import related
from .search import search


def token():
    return secrets.token_hex(16)


@dataclass
class Page:
    mode: str
    size: int
    groups: list = field(default_factory=list)
    applied: dict = field(default_factory=dict)
    index: int = 0
    anchor: dict = None
    pool: Round = None
    locked: int = None
    status: str = "ok"
    detail: str = ""
    last_media: list = None

    def items(self):
        return [g[0] for g in self.groups if g]


@dataclass
class Session:
    page: Page
    id: str = field(default_factory=token)
    revision: int = 1
    touched: float = field(default_factory=time.monotonic)
    stack: list = field(default_factory=list)
    receipts: dict = field(default_factory=dict)
    handles: dict = field(default_factory=dict)
    selection: object = None
    active_mix: str = None
    extra: dict = field(default_factory=dict)

    def push(self, page):
        self.stack = self.stack[-49:] + [self.page]
        self.page = page


class Discovery:
    def __init__(self, lib, traits=None, *, now=None, choose=None):
        self.lib = lib
        self.traits = traits or TraitSession(lib)
        self.now = now or (lambda: datetime.now().astimezone())
        self.choose = choose or secrets.choice
        self.sessions = OrderedDict()
        self.scope = self.identity()

    def identity(self):
        return self.lib.root, self.lib.owner, id(self.lib.db)

    def expire(self):
        switched = self.scope != self.identity()
        for sid, s in list(self.sessions.items()):
            if switched or time.monotonic() - s.touched >= 1800:
                self.close(s)
        self.scope = self.identity()

    def close(self, s):
        self.sessions.pop(s.id, None)
        s.selection = None
        s.handles.clear()
        s.stack.clear()

    def routes(self):
        return {"discover_inspirations": self.discover, "continue_discovery": self.advance}

    def build(self, view, opts, items=()):
        opts = deepcopy(opts)
        mode = opts.pop("mode")
        size = opts.pop("page_size", 3)
        require(type(size) is int and 1 <= size <= 5)
        p = Page(mode, size)
        filters = opts.get("filters", {})
        if mode != "search":
            require(not filters.get("include_full_text"), "查全文仅对本次搜索有效")
        if mode == "search":
            p.groups, p.applied = search(view, opts, self.now())
            if not p.groups:
                if opts.get("direct"):
                    p.status, p.detail = "unavailable", "指定版本不可用或与条件不符，请核对原件"
                else:
                    p.status, p.detail = "empty", "没有匹配项。可以调整一项条件或手选"
        elif mode == "related":
            p.anchor = items[0] if items else pick(opts["anchor"])
            p.groups, p.applied = related(view, p.anchor, opts, self.now())
            if not p.groups:
                p.status = "empty"
                p.detail = (
                    "没有已保存的联系" if p.applied["relation"] == "history" else "没有可核实的比较依据"
                )
        elif mode == "explore":
            if not items and isinstance(opts.get("locked"), dict):
                items = [pick(opts["locked"])]
                opts["locked"] = 0
            count = opts.get("count", 2 if items else 1)
            require(count in (1, 2) and len(items) <= count)
            p.locked = opts.get("locked", 0 if len(items) == 1 and count == 2 else None)
            if "replace" in opts:
                require(opts["replace"] in (0, 1) and count == 2)
                p.locked = 1 - opts["replace"]
            require(p.locked is None or (count == 2 and 0 <= p.locked < len(items)))
            if len(items) == 1:
                require(count == 2 and p.locked == 0, "请选择要保留的素材")
            require(
                all(view.usable(i) and view.valid(view.get(i["target"])) for i in items),
                "请重新选择可用的当前版本",
            )
            p.pool = Round.start(view, opts, self.now(), count)
            p.applied = dict(filters=p.pool.filters, count=count, cross_media=p.pool.cross)
            p.pool.seen.update(origin(view, i) for i in items)
            p.groups = [[i] for i in items]
        else:
            raise ValueError("请选择搜索、关联或随机探索")
        return p

    def draw(self, s, view, opts, initial=False):
        p = s.page
        require(p.pool is not None)
        current = p.items()
        locked = p.locked
        slot = opts.get("replace")
        if initial and len(current) == 1 and slot == 1:
            slot = None
        if slot is not None:
            require(slot in (0, 1) and len(current) == 2 and locked != slot, "请不要替换固定项")
            locked = 1 - slot
        if opts.get("action") == "restart":
            require(opts.get("confirmed") is True, "请先确认重新抽一轮")
            p = Page("explore", p.size, p.groups, dict(p.applied), locked=locked)
            old_pool = s.page.pool
            f = deepcopy(old_pool.filters)
            if f.get("time", {}).get("period"):
                f["time"].pop("from", None)
                f["time"].pop("to", None)
            p.pool = Round.start(
                view, dict(filters=f, cross_media=old_pool.cross), self.now(), old_pool.count
            )
            p.applied["filters"] = p.pool.filters
        avoid = [origin(view, i) for i in current if view.usable(i)] if p is not s.page else []
        single = opts.get("count") == 1 and p.status == "one_left"
        media = opts.get("media", p.last_media if single else None)
        status, items = p.pool.draw(
            view, current, locked, self.choose, media=media, avoid=avoid, single=single
        )
        if items is current:
            s.page.status = status
            s.page.last_media = media if status == "one_left" else None
            return
        if single:
            p.status = "exhausted"
            p.last_media = None
        new = Page(
            "explore", p.size, [[i] for i in items], p.applied, pool=p.pool, locked=locked, status=status
        )
        if not initial or current:
            s.push(new)
        else:
            s.page = new

    def render(self, s, view):
        p = s.page
        ok = lambda i: view.usable(i)
        anchor_ok = not p.anchor or ok(p.anchor)
        slots = {}

        def card(item, slot):
            if not anchor_ok or not ok(item):
                return None
            handle = f"{s.id[:8]}-{s.revision}-{slot}-{signature(item)[:14]}"
            slots[handle] = item
            return view.card(item, handle)

        anchor = card(p.anchor, "origin") if p.anchor else None
        end = len(p.groups) if p.pool else p.index + p.size
        groups = []
        changed = not anchor_ok
        for idx in range(p.index, min(len(p.groups), end)):
            group = p.groups[idx]
            visible = [i for i in group if anchor_ok and ok(i)]
            changed |= len(visible) != len(group)
            if visible:
                first = card(visible[0], idx)
                first.update(other_ranges=len(visible) - 1, slot=idx if p.pool else idx - p.index)
                groups.append(first)
        s.handles = slots
        status = "changed" if changed else p.status
        actions = ["close", "pivot"]
        if s.stack:
            actions.append("back")
        more = anchor_ok and any(ok(i) for g in p.groups[end:] for i in g)
        if more:
            actions.append("next")
        if any(g["other_ranges"] for g in groups):
            actions.append("expand")
        if slots:
            actions.append("select")
        if p.pool:
            actions += ["restart"]
            if p.locked is not None:
                actions.append("unlock")
            elif len(groups) == 2:
                actions.append("lock")
            if not changed:
                actions.append("swap")
        if s.selection and s.selection.valid(view):
            actions += ["consume"]
        else:
            if s.selection:
                s.selection.invalidate()
            s.selection = None
        result = dict(
            session_id=s.id,
            revision=s.revision,
            mode=p.mode,
            status=status,
            applied=p.applied,
            groups=groups,
            has_more=more,
            actions=actions,
        )
        if p.pool:
            result["locked"] = p.locked
            notices = {
                "one_left": "只剩一件，可以单看这一件或返回。",
                "empty": "没有符合条件的收藏，可以查看最近收下的素材。",
                "exhausted": "这一轮没有新的合适素材了。",
                "single": "目前只有这一件可看。",
                "same_medium": "这两件来自同一种媒介。",
                "cross_media_unavailable": "当前凑不齐两种媒介，已保留原来的条件。",
            }
            if p.status in notices:
                result["detail"] = notices[p.status]
        if anchor:
            result["anchor"] = anchor
        if changed:
            result["detail"] = "目标或依据已变，请重新查找或选择仍可用的项目"
        elif p.detail:
            result["detail"] = p.detail
        if s.selection:
            result["selection_id"] = s.selection.id
            if "measurements" in s.extra:
                readings = []
                for m in s.extra["measurements"]:
                    try:
                        t = view.index.read(m["trait"])
                        if t["state"] == "current":
                            readings.append(
                                dict(trait=m["trait"], value=t["value"], sources=t["sources"])
                            )
                    except LookupError:
                        continue
                result.update(measurements=readings, question=None)
            elif "handoff" in s.extra or "selection" in s.extra:
                result["handoff" if "handoff" in s.extra else "selection"] = s.selection.summary(view)
            elif "open_slot" in s.extra:
                result["opened"] = s.selection.describe(view, s.extra["open_slot"])
            else:
                result.update(s.extra)
            if s.selection.hints:
                actions.append("cancel_hint")
        return deepcopy(result)

    def discover(self, operation, mode, **opts):
        self.expire()
        required(operation)
        fingerprint = signature(mode, opts)
        with snapshot(self.lib) as view:
            for s in self.sessions.values():
                if operation in s.receipts:
                    return self.retry(s, view, operation, fingerprint)
            opts["mode"] = mode
            try:
                s = Session(self.build(view, opts))
                if s.page.pool:
                    self.draw(s, view, opts, True)
            except (KeyError, ValueError, TypeError) as exc:
                return dict(
                    status="clarify", detail=str(exc), groups=[], actions=["discover_inspirations"]
                )
            if len(self.sessions) >= 20:
                self.close(next(iter(self.sessions.values())))
            self.sessions[s.id] = s
            s.receipts[operation] = (fingerprint, s.revision)
            return self.render(s, view)

    def retry(self, s, view, op, fingerprint):
        stamp, version = s.receipts[op]
        if stamp != fingerprint or version != s.revision or op != next(reversed(s.receipts)):
            return dict(status="stale", revision=s.revision, detail="操作已改变，请使用当前页")
        result = self.render(s, view)
        if "hint" in result:
            result.pop("hint")
            result["replayed"] = True
        return result

    def handles(self, s, view, opts):
        handles = opts.get("items", [])
        require(handles and len(set(handles)) == len(handles), "请使用当前页的不同句柄")
        entries = [s.handles.get(h) for h in handles]
        if not all(i and view.usable(i) for i in entries):
            raise LookupError("目标或依据已变，请重新选择")
        return entries

    def navigate(self, s, view, action, opts):
        from .use import Selection

        if action == "cancel_hint" and not opts.get("hint_operation"):
            raise ValueError("请指定原提示请求")
        if s.selection and action not in ("cancel_hint", "select"):
            for op in list(s.selection.hints):
                s.selection.cancel(op)
        p = s.page
        if action == "back":
            require(s.stack, "已经是第一屏")
            s.page = s.stack.pop()
            if p.applied.get("filters", {}).get("include_full_text") and s.page.applied is not p.applied:
                s.selection = None
        elif action == "next":
            require(not p.pool and p.index + p.size < len(p.groups), "已到最后一页")
            s.push(Page(p.mode, p.size, p.groups, p.applied, p.index + p.size, p.anchor))
        elif action == "expand":
            (item,) = self.handles(s, view, opts)
            group = next((g for g in p.groups if item in g), None)
            require(group and len(group) > 1)
            s.push(Page(p.mode, p.size, [[i] for i in group], p.applied, anchor=p.anchor))
        elif action == "pivot":
            items = self.handles(s, view, opts) if opts.get("items") else []
            if any(i.get("full") and view.excerpt_only(view.get(i["target"])) for i in items):
                raise ValueError("请回到已收下的摘录再继续")
            require(opts.get("mode"), "请说明接下来的发现方式")
            dest = self.build(view, opts, items)
            if p.applied.get("filters", {}).get("include_full_text"):
                # A one-off full-text grant cannot be revived by back or a previous ticket.
                s.selection = None
                s.stack = [page for page in s.stack if page.applied is not p.applied]
                s.page = dest
            else:
                s.push(dest)
            if dest.pool:
                self.draw(s, view, opts, True)
        elif action in ("lock", "unlock"):
            require(p.pool and len(p.groups) == 2)
            lock = None
            if action == "lock":
                (entry,) = self.handles(s, view, opts)
                lock = p.items().index(entry)
            p.locked = lock
        elif action in ("swap", "restart"):
            self.draw(s, view, dict(opts, action=action))
        elif action == "select":
            entries = self.handles(s, view, opts)
            s.selection = Selection(self, s, entries, opts.get("purpose", "open"), view)
            s.extra = dict(selection=s.selection.summary(view))
        elif action == "cancel_hint":
            require(s.selection is not None)
            s.selection.cancel(opts["hint_operation"])
        else:
            raise ValueError("未知发现操作")

    def advance(self, session_id, revision, operation, action, **opts):
        self.expire()
        s = self.sessions.get(session_id)
        if not s:
            return dict(status="expired", detail="本轮已经结束，请重新开始")
        self.sessions.move_to_end(s.id)
        s.touched = time.monotonic()
        stamp = signature(revision, action, opts)
        try:
            with snapshot(self.lib) as view:
                if operation in s.receipts:
                    return self.retry(s, view, operation, stamp)
                if revision != s.revision:
                    return dict(status="stale", revision=s.revision)
                if action == "close":
                    self.close(s)
                    return dict(status="closed")
                if action != "consume":
                    old_page = s.page
                    self.navigate(s, view, action, opts)
                    if action != "select":
                        s.extra = {}
                    if old_page is not s.page:
                        s.selection = None
                    s.revision += 1
                    s.receipts[required(operation)] = (stamp, s.revision)
                    return self.render(s, view)
                sel = s.selection
                if not sel or sel.id != opts.pop("selection_id", None):
                    raise LookupError("选择需要重新核对")
                sel.check(view)
            # P2 owns its write transactions. Never invoke it inside the read snapshot.
            extra = sel.consume(operation, **opts)
            if opts.get("use") != "hint":
                s.revision += 1
            s.receipts[operation] = (stamp, s.revision)
            if "opened" in extra:
                s.extra = dict(open_slot=opts.get("slot", 0))
            elif "measurements" in extra:
                s.extra = dict(measurements=[dict(trait=m["trait"]) for m in extra["measurements"]])
            else:
                s.extra = extra
            with snapshot(self.lib) as view:
                return self.render(s, view)
        except LookupError:
            return dict(
                status="changed", revision=s.revision, detail="目标、依据或权限已变化，请重新选择"
            )
        except (TypeError, ValueError) as error:
            return dict(status="clarify", revision=s.revision, detail=str(error))

    def ticket(self, discovery_id):
        self.expire()
        for s in self.sessions.values():
            if s.selection and s.selection.id == discovery_id:
                return s.selection
        raise LookupError("发现选择已过期")
