"""D4. Server-held pins follow pages, media reads and the final P2 write."""

from base64 import b64encode
from secrets import token_hex

from .. import excerpts, media
from ..records import ref, required
from .catalog import mode, position, require, snapshot


class Selection:
    def __init__(self, engine, session, items, purpose, view):
        self.engine, self.session, self.items = engine, session, items
        self.id = token_hex(16)
        self.purpose = purpose
        self.targets = [i["target"] for i in items]
        self.mix_id = None
        self.hints = {}
        self.saved = None
        self.notes = []
        self.revoked = False
        for item in items:
            row = view.get(item["target"], item.get("historical"))
            notes = [] if item.get("historical") else view.voices(row)
            self.notes.append([ref(v) for v in notes])

    def invalidate(self):
        self.revoked = True
        if self.session.selection is self:
            self.session.selection = None

    def valid(self, view):
        if self.revoked:
            return False
        s = self.session
        if self.engine.sessions.get(s.id) is not s or self.engine.identity() != self.engine.scope:
            return False
        if not all(view.usable(i) for i in self.items):
            return False
        if self.saved and not view.valid(view.get(self.saved)):
            return False
        return True

    def check(self, view, *, current=False):
        if self.session.selection is self and not self.valid(view):
            self.invalidate()
        if self.session.selection is not self:
            raise LookupError("选择或依据已变化，请重新选择")
        if current and any(
            i.get("historical") or i.get("standalone") or view.excerpt_only(view.get(i["target"]))
            for i in self.items
        ):
            raise ValueError("请重新选择有权取用的当前版本或摘录")

    def summary(self, view):
        return [
            dict(
                target=i["target"],
                asset=ref(view.asset(row, True)),
                position=position(row),
                capabilities=view.caps(row, i.get("historical"), i.get("full")),
                reasons=i["reasons"],
                purpose=self.purpose,
                historical=bool(i.get("historical")),
            )
            for i in self.items
            for row in [view.get(i["target"], True)]
        ]

    def guard(self):
        self.engine.expire()
        with snapshot(self.engine.lib) as view:
            self.check(view, current=True)

    def check_mix(self, mid):
        # Browsing invalidates page credentials but must not discard a confirmed pair.
        self.engine.expire()
        with snapshot(self.engine.lib) as view:
            if self.session.active_mix != mid:
                raise LookupError("该搭配已被替换")
            if not self.valid(view):
                self.invalidate()
                raise LookupError("搭配依据已失效")

    def bind(self, result, *, confirmed_pair=False):
        mid = result["mix_id"]
        if confirmed_pair:
            self.session.active_mix = mid
            self.engine.traits.pending[mid]["guard"] = lambda: self.check_mix(mid)
        else:
            self.engine.traits.pending[mid]["guard"] = self.guard
        return mid

    def cancel(self, op):
        require(op in self.hints, "当前没有这个提示请求")
        mid = self.hints.pop(op)
        if mid:
            self.engine.traits.pending.pop(mid, None)

    def consume(
        self,
        operation,
        use,
        confirmed=False,
        text=None,
        intent="",
        style="imagine",
        hint_operation=None,
        slot=None,
        **extra,
    ):
        require(not extra)
        required(operation)
        traits = self.engine.traits
        if use == "hint" and len(self.items) > 1 and slot is not None:
            raise ValueError("单件提示请只选择这一件后再试")
        if slot is None:
            slot = 0
        require(0 <= slot < len(self.items))
        if use in ("read", "open", "handoff"):
            with snapshot(self.engine.lib) as view:
                self.check(view, current=use == "handoff")
                if use == "handoff":
                    return dict(handoff=self.summary(view))
                return dict(opened=self.describe(view, slot))
        self.guard()
        if use == "together":
            require(len(self.items) >= 2, "请先选两件")
            result = traits.mix(self.targets, style="together")
            self.mix_id = self.bind(result, confirmed_pair=True)
            return dict(mix_id=self.mix_id, hint=None)
        require(confirmed is True, "需要孩子明确要求")
        if use == "keep":
            mid = self.hints.get(hint_operation) if hint_operation else self.mix_id
            require(mid and (text or hint_operation), "请先并置并明确要留下的原话或提示")
            answer = traits.keep(mid, operation, True, text=text)
            self.saved = answer["record"]
            return dict(saved=answer)
        if use == "measure":
            report = traits.observe(self.targets[slot], intent="")
            return dict(measurements=report["preview"]["measurements"], question=None)
        if use == "hint":
            if len(self.targets) == 1:
                report = traits.observe(self.targets[0], intent=required(intent))
                self.hints[operation] = None
                return dict(hint=report["context"]["question"], producer="algorithm")
            require(style in ("similar", "contrast", "transfer", "imagine"))
            result = traits.mix(self.targets, style=style, intent=intent)
            self.hints[operation] = self.bind(result)
            return dict(hint=result["hint"], producer=result["producer"])
        raise ValueError("不支持的取用方式")

    def describe(self, view, slot):
        item = self.items[slot]
        row = view.get(item["target"], True)
        a = view.asset(row, True)
        result = view.card(item, None)
        result.pop("handle")
        result.update(text=view.text(row, item.get("full")), url=a.get("url"))
        notes = []
        if not item.get("historical"):
            for note in view.sources(row):
                if note is row:
                    continue
                if note.get("text"):
                    notes.append(dict(ref(note), text=note["text"][:4000], author=note.get("author")))
                elif ref(note) in self.notes[slot]:
                    entry = dict(ref(note), **position(note))
                    for t in view.traits(note):
                        if t["method"] == "transcription":
                            entry["transcript"] = dict(ref(t), text=t["label"], producer=t["producer"])
                    notes.append(entry)
        result["notes"] = notes
        return result

    def page(self, slot):
        with snapshot(self.engine.lib) as view:
            self.check(view)
            require(0 <= slot < len(self.items))
            return self.describe(view, slot)

    def file(self, slot, action, payload):
        with snapshot(self.engine.lib) as view:
            self.check(view)
            item = self.items[slot]
            row = view.get(item["target"], True)
            a = view.asset(row, True)
            if action == "page":
                page = payload["page"]
                require(a.get("mime") == "application/pdf" and row.get("page", page) == page)
                result = excerpts.render(view.lib._bytes(a), page)
                return dict(png=result["png"], page=page, pages=result["pages"])
            require(action == "file" and mode(a) == "image" and payload.get("target") == ref(a))
            return dict(mime=a["mime"], data=b64encode(view.lib._bytes(a)).decode())

    def audio(self, slot, note=None, *, binary=False):
        with snapshot(self.engine.lib) as view:
            self.check(view)
            require(0 <= slot < len(self.items))
            row = view.get(self.targets[slot], True)
            a = view.asset(row, True)
            if note:
                require(note in self.notes[slot])
                row = a = view.get(note)
                if not view.valid(row):
                    self.invalidate()
                    raise LookupError("口述已不可用")
            require(a.get("mime") == "audio/wav", "没有可回听的本地音轨")
            start = row.get("start_ms", row.get("at_ms", 0))
            end = row.get("end_ms", a["duration_ms"])
            if binary:
                data = view.lib._bytes(a)
                if row["kind"] == "span":
                    data = media.clip(data, start, end)
                return {"audio": b64encode(data).decode()}
            return dict(
                source=ref(a),
                target=ref(row),
                title=a.get("title") or "当时的原声",
                duration_ms=end - start,
                origin_ms=start,
                original_position=position(row),
            )

    def read_sound(self, slot, note):
        return self.audio(slot, note, binary=True)
