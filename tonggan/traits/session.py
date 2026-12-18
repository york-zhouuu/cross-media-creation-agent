"""Codex tool scope. Unconfirmed interpretations and combinations live only in this instance."""

import json
import secrets
import time

from ..records import now, ref, required
from .feedback import respond
from .index import inputs, source
from .jobs import Jobs
from .providers import LocalProvider, analyze


class TraitSession:
    def __init__(self, lib, *, sound=None, provider=None):
        self.lib = lib
        self.index = Jobs(lib)
        self.sound = sound
        self.provider = provider or LocalProvider()
        self.pending = {}

    def _enabled(self):
        if not self.lib.traits_enabled:
            raise ValueError("当前未启用特质生产")

    def expire(self):
        for key in list(self.pending):
            if self.pending[key]["until"] <= time.monotonic():
                del self.pending[key]

    def _remember(self, kind, value):
        self.expire()
        if len(self.pending) >= 100:
            self.pending.pop(next(iter(self.pending)))
        key = kind + "_" + secrets.token_hex(16)
        self.pending[key] = dict(kind=kind, until=time.monotonic() + 1800, value=value)
        return key

    def _ticket(self, kind, key):
        self.expire()
        entry = self.pending.get(key)
        if not entry or entry["kind"] != kind:
            raise LookupError("结果已过期或不属于当前会话")
        return entry["value"]

    def inspect(self, target, history=False):
        self._enabled()
        inputs(self.lib, target, current=False)
        result = dict(target=target, job=self.index.status(target), traits=self.index.visible(target))
        if history:
            audit = []
            for row in self.lib.db.execute(
                "SELECT body FROM trait_feedback WHERE owner=? ORDER BY seq", (self.lib.owner,)
            ):
                event = json.loads(row[0])
                if event["subject"] == target:
                    if event.get("expression"):
                        try:
                            self.lib._resolve(event["expression"])
                        except LookupError:
                            continue
                    audit.append(event)
            result["feedback"] = audit
            result["versions"] = [
                ref(r)
                for r in self.lib.db.execute(
                    "SELECT id,version FROM trait_history WHERE owner=? AND subject=? AND sv=? ORDER BY rowid",
                    (self.lib.owner, target["id"], target["version"]),
                )
                if r["id"] not in self.lib.blocked
            ]
        return result

    def explain(self, trait):
        return self.index.read(trait, trace=True)

    def _candidate(self, target, label, method="codex_interpretation", version="session"):
        subject, _ = inputs(self.lib, target)
        if self.index.state(subject, label) != "current":
            return {"state": "suppressed"}
        doc = dict(
            label=required(label),
            producer="codex" if method == "codex_interpretation" else "model",
            subjects=[source(subject, "subject")],
            method=method,
            method_version=version,
            evidence=[dict(source=ref(subject), basis="interpretation")],
            scope="session",
            stage="use",
            state="candidate",
            version=1,
            created_at=now(),
        )
        doc["id"] = self._remember("candidate", doc)
        return doc

    def produce(self, target, task="base", authorized=False, interpretation=None):
        self._enabled()
        if task == "base":
            self.index.ensure(target, stage="collection", force=True)
            return self.inspect(target)
        if task == "suggest":
            if authorized is not True:
                return {"state": "denied"}
            return self._candidate(target, required(interpretation))
        result = analyze(self.index, target, task, self.provider, authorized)
        if result["state"] == "candidate":
            return self._candidate(
                target, result["label"], "model_interpretation", result["method_version"]
            )
        return result

    def feedback(self, operation, trait, action, text=None):
        self._enabled()
        if trait["id"].startswith("candidate_"):
            original = self._ticket("candidate", trait["id"])
            if ref(original) != trait:
                raise ValueError("候选版本不符")
        else:
            original = self.index.read(trait)
        return respond(self.index, original, operation, action, text)

    def observe(self, target=None, intent="", region=None, temporary=None, manual=None):
        from .observe import examine, temporary_sound

        self._enabled()
        if (target is None) == (temporary is None):
            raise ValueError("请指定一个已存目标或本次临时选择")
        if temporary is not None:
            return temporary_sound(self.sound, temporary, intent, manual)
        return examine(self.index, target, intent, region, manual)

    def mix(self, targets, style="together", intent="", previous=None, locked=(), suggestion=None):
        from .associations import combine

        self._enabled()
        return combine(self, targets, style, intent, previous, locked, suggestion)

    def keep(self, mix_id, operation, confirmed, text=None):
        from .associations import retain

        self._enabled()
        return retain(self, mix_id, operation, confirmed, text)

    def dismiss(self, mix_id):
        self._ticket("mix", mix_id)
        del self.pending[mix_id]
        return {"state": "closed"}

    def routes(self):
        return {
            "read_traits": self.inspect,
            "trace_trait": self.explain,
            "produce_traits": self.produce,
            "respond_trait": self.feedback,
            "observe_source": self.observe,
            "mix_sources": self.mix,
            "keep_association": self.keep,
            "close_mix": self.dismiss,
        }
