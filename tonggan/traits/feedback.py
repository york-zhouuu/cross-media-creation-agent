"""User decisions are append-only and scoped to the subject version and normalized statement."""

import json

from ..records import Conflict, encode, now, ref, required
from .index import decision, inputs, signature, source, trait


def commit(lib, operation, payload, write):
    if not lib.traits_enabled:
        raise ValueError("特质功能未启用")
    key = "p2/" + required(operation)
    fingerprint = signature(payload)
    with lib.db:
        lib.db.execute("BEGIN IMMEDIATE")
        row = lib.db.execute(
            "SELECT * FROM operations WHERE owner=? AND operation=?", (lib.owner, key)
        ).fetchone()
        if row:
            if row["fingerprint"] != fingerprint:
                raise Conflict("操作已确认，请勿换内容重试")
            return json.loads(row["result"])
        result = write(now())
        lib.db.execute(
            "INSERT INTO operations VALUES(?,?,?,?)", (lib.owner, key, fingerprint, encode(result))
        )
        return result


def respond(index, original, operation, action, text=None):
    lib = index.lib
    target = ref(original["subjects"][0])
    label = original["label"]
    inputs(lib, target)
    if action not in ("add", "deny", "correct", "accept", "dispute"):
        raise ValueError("不支持的反馈")
    if action in ("correct", "add"):
        required(text)
    if action == "correct" and decision(target, text) == decision(target, label):
        raise ValueError("修改后的描述与原描述一致")
    measured = original.get("value") is not None
    if measured and action in ("deny", "correct"):
        action = "dispute"

    def write(at):
        inputs(lib, target)
        if original["scope"] == "source":
            current = index.read(ref(original))
            if current["state"] == "history":
                raise Conflict("该特质已更新，请重新核对")
        event = dict(
            action=action,
            original=ref(original),
            subject=target,
            label=label,
            at=at,
            producer=original["producer"],
            method=original["method"],
            method_version=original["method_version"],
            explanation=text,
            actor="child",
        )
        # No recording of the conversation, only the specific decision and its basis.
        if original["scope"] == "session":
            event["basis"] = original["evidence"]
        explanation = None
        correcting_voice = action == "correct" and original["method"] == "transcription"
        if text and action in ("correct", "add", "dispute") and not correcting_voice:
            explanation = lib._express(at, text=text, sources=[target])
            event["expression"] = ref(explanation)
        if correcting_voice:
            from .providers import publish_transcript
            # Restoring an earlier wording is an explicit decision too.
            if index.state(target, text) != "current":
                restore = dict(event, action="accept", label=text, explanation=None)
                index.db.execute(
                    "INSERT INTO trait_feedback(owner,decision,action,body) VALUES(?,?,?,?)",
                    (lib.owner, decision(target, text), "accept", encode(restore)),
                )
            event["transcript"] = publish_transcript(
                index, target, text, "manual-1", "use", correction_of=ref(original)
            )
        index.db.execute(
            "INSERT INTO trait_feedback(owner,decision,action,body) VALUES(?,?,?,?)",
            (lib.owner, decision(target, label), action, encode(event)),
        )
        if explanation:
            item = trait(
                text,
                "personal_feedback",
                [dict(quote=text, expression=ref(explanation))],
                producer="child",
                sources=[source(explanation, "feedback")],
            )
            index.publish(target, [item], family="personal", stage="use")
        if action == "accept" and original["scope"] == "session":
            item = trait(
                label,
                "confirmed_interpretation",
                original["evidence"] + [{"confirmed_by": "child"}],
                producer=original["producer"],
                method_version=original["method_version"],
            )
            index.publish(target, [item], family="confirmed", stage="use")
        return event

    return commit(lib, operation, ["feedback", ref(original), target, action, text], write)
