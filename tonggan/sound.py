"""一个 stdio 工具会话持有一组短期请求。仅经明确确认才交给 P1.1。"""
from base64 import b64decode, b64encode
from pathlib import Path
import json
import secrets
import sqlite3
import sys
from time import monotonic

from . import media
from .records import Library, SaveFailed, encode, now, ref, required

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/star-rhythm"
LIMIT = 8 * 1024 * 1024
TTL = 30 * 60


def check(value, message):
    if not value:
        raise ValueError(message)


def token():
    return secrets.token_hex(16)


def inspect(data):
    check(len(data) <= LIMIT, "请使用不超过 8 MiB 的短 WAV 录音")
    return media.describe(data, "audio/wav")


def decode(audio):
    check(len(audio) <= (LIMIT + 2) // 3 * 4, "文件过大，请选择短录音")
    try:
        return b64decode(audio, validate=True)
    except ValueError as error:
        raise ValueError("声音传输不完整，请重选") from error


def bounds(start, end):
    return dict(start_ms=start, end_ms=end, duration_ms=end - start)


class SoundSession:
    def __init__(self, library, provided=None):
        self.lib = library
        self.pending = {}
        self.files = {"beat-a": EXAMPLES / "beat-a.wav", "beat-b": EXAMPLES / "beat-b.wav"}
        if provided:
            self.files["provided"] = Path(provided).resolve(strict=True)

    def expire(self):
        for key in list(self.pending):
            if monotonic() >= self.pending[key]["deadline"]:
                del self.pending[key]

    def _lookup(self, request_id, selection_id=None):
        self.expire()
        state = self.pending.get(request_id)
        check(state, "请求已过期或不属于当前会话，请重新打开")
        if selection_id is not None:
            check(state["info"]["selection_id"] == selection_id, "选择与请求不匹配")
        return state

    def _load(self, target):
        """返回原件与可选焦点。调用参数永远不能指定本地路径。"""
        if isinstance(target, str):
            check(target in self.files, "只能读取明确交付的声音")
            path = self.files[target]
            check(path.is_file(), "文件已不可用，请重选")
            with path.open("rb") as stream:
                data = stream.read(LIMIT + 1)
            title = {"beat-a": "鼓点甲", "beat-b": "鼓点乙"}.get(target, path.name)
            return data, dict(id=target, version=1, title=title, source="file", **inspect(data)), None
        focus = self.lib._resolve(target)
        original = self.lib._resolve(focus["asset"], "asset") if focus["kind"] == "span" else focus
        check(original.get("mime") == "audio/wav", "这个目标没有可回听的本地音轨")
        data = self.lib.content(**ref(original))
        inspect(data)
        return data, original, focus

    def open(self, intent="collect", target=None, discovery_id=None, slot=0, note=None):
        self.expire()
        check(intent in ("collect", "create", "record", "comment", "listen"), "请选择声音操作")
        check(intent != "record" or target is None, "录新声音无需指定旧素材")
        if intent == "comment":
            check(isinstance(target, dict), "请先选定要补充的整首或片段")
        if intent == "listen":
            check(target is not None or discovery_id, "请指定要回听的原声或片段")
        check(len(self.pending) < 64, "请结束已打开的操作再试")
        info = dict(request_id=token(), selection_id=token(), intent=intent, state="pending",
                    library=self.lib.root.name)
        state = dict(info=info, deadline=monotonic() + TTL, data=None, checks=[])
        if discovery_id:
            check(intent == "listen" and target is None, "发现凭据仅用于回听本次选择")
            selection = self.discovery.ticket(discovery_id)
            info.update(selection.audio(slot, note))
            state["discovery"] = discovery_id, slot, note
        elif target is not None:
            data, original, focus = self._load(target)
            state["data"] = data
            info.update(source=ref(original), title=original.get("title") or "声音记录",
                        duration_ms=original["duration_ms"])
            if focus:
                check(focus["kind"] != "expression" or intent == "listen", "口述只能回听")
                info["target"] = ref(focus)
                state["checks"] = [ref(original)]
                if focus["kind"] == "span":
                    state["checks"].append(ref(focus))
                    info.update(start_ms=focus.get("start_ms", focus.get("at_ms")),
                                end_ms=focus.get("end_ms", original["duration_ms"]))
        self.pending[info["request_id"]] = state
        return dict(info)

    def stage(self, request_id, selection_id, audio, title, recording=False):
        state = self._lookup(request_id, selection_id)
        info = state["info"]
        check(info["state"] == "pending" and not info.get("target")
              and info["intent"] in ("collect", "create", "record"), "请重新打开导入页")
        data = decode(audio)
        meta = inspect(data)
        info.update(title=required(title), duration_ms=meta["duration_ms"],
                    source=dict(id=token(), version=1))
        state.update(data=data, captured_at=now() if recording else None)
        return dict(info)

    def audio(self, request_id, selection_id, source):
        state = self._lookup(request_id, selection_id)
        if "discovery" in state:
            check(source == state["info"]["source"] and state["info"]["state"] == "pending", "请重新选择")
            ticket, slot, note = state["discovery"]
            return self.discovery.ticket(ticket).read_sound(slot, note)
        check(state["data"] and source == state["info"]["source"], "音频与本次来源不符")
        return {"audio": b64encode(state["data"]).decode()}

    def result(self, request_id, selection_id=None):
        state = self._lookup(request_id, selection_id)
        if "discovery" in state:
            ticket, slot, note = state["discovery"]
            self.discovery.ticket(ticket).audio(slot, note)
        return dict(state["info"])

    def close(self, request_id, selection_id, cancel=False):
        state = self._lookup(request_id, selection_id)
        info = state["info"]
        if cancel and "discovery" in state:
            del self.pending[request_id]
            return dict(request_id=request_id,state="cancelled",intent="listen")
        if cancel:
            check(info["state"] in ("pending", "cancelled"), "已确认的内容不能按取消处理")
            state["data"] = None
            info.update(state="cancelled")
            return dict(info)
        del self.pending[request_id]
        return dict(request_id=request_id, state="ended")

    def confirm(self, request_id, selection_id, source, action, **values):
        state = self._lookup(request_id, selection_id)
        info = state["info"]
        check(info.get("source") == source and state["data"], "来源或版本不匹配，请重新选择")
        stamp = media.digest(encode([action, source, values]).encode())
        if info["state"] == "confirmed":
            check(stamp == state["stamp"], "此选择已有不同结果，请重新打开")
            return dict(info)
        check(info["state"] == "pending", "请求已取消")
        intent = info["intent"]
        allowed = {"collect": ("whole", "span"), "create": ("use", "span"),
                   "comment": ("voice", "text"), "record": ("whole", "span"), "listen": ()}
        check(action in allowed[intent], "本次操作不支持此动作")
        original = dict(data=state["data"], title=info["title"],
                        source="recording" if state.get("captured_at") else "file",
                        captured_at=state.get("captured_at"))
        result = dict(action=action, source=source, temporary=action == "use")
        existing = bool(state["checks"])

        def save(kind, **args):
            return self.lib.save("selection/" + selection_id, kind, checks=state["checks"], **args)

        if action in ("span", "use"):
            check(set(values) == {"start_ms", "end_ms"}, "请给出完整选段")
            position = media.position(info, **values)
            result.update(bounds(position["start_ms"], position["end_ms"]))
            if action == "use":
                for target in state["checks"]:
                    self.lib._resolve(target, editing=True)
            else:
                row = (save("span", asset=source, **position) if existing else
                       save("capture", position=position, **original))
                result.update(record=ref(row), source=row["asset"])
        elif action == "whole":
            check(not values, "收藏整首无需区间")
            if existing:
                favorite = self.lib.favorite_state(source["id"])
                save("favorite", target=source, active=True, expected=favorite["version"])
                record = source
            else:
                record = ref(save("asset", **original))
            result.update(record=record, source=record, **bounds(0, info["duration_ms"]))
        else:
            check(set(values) == {action}, "请选择一条语音或文字")
            message = {"voice": decode(values["voice"])} if action == "voice" else values
            if "voice" in message:
                inspect(message["voice"])
            row = save("express", sources=[info["target"]], **message)
            result.update(record=ref(row), target=info["target"])
        info.update(state="confirmed", selection=result)
        state["stamp"] = stamp
        return dict(info)

    def manage(self, operation, action, target, **values):
        """对话中直接执行已明确的整首收藏、文字追加和表达收藏。"""
        op = "conversation/" + required(operation)
        if action == "whole" and isinstance(target, str):
            check(not values, "收藏整首无需区间")
            data, record, _ = self._load(target)
            return self.lib.save(op, "asset", data=data, title=record["title"])
        if action == "text" and isinstance(target, list):
            check(target, "请先指定原声或片段")
            options = []
            for item in target:
                row = self.lib._resolve(item)
                check(row["kind"] in ("asset", "span"), "请先指定原声或片段")
                view, = self.lib.read("record", **item)
                options.append(dict(
                    title=view.get("original", view).get("title") or "声音记录",
                    target=item, playable=view["playable"],
                    position={k: row[k] for k in ("start_ms", "end_ms", "at_ms") if k in row},
                    listen=dict(intent="listen", target=item) if view["playable"] else None))
            if len(options) > 1:
                return dict(state="choose", saved=False, choices=options)
            target = target[0]
        row = self.lib._resolve(target)
        if action == "text" and set(values) == {"text"}:
            check(row["kind"] in ("asset", "span"), "请先指定原声或片段")
            return self.lib.save(op, "express", sources=[target], checks=[target], **values)
        if action == "favorite" and set(values) == {"active", "expected"}:
            return self.lib.save(op, "favorite", target=target, **values)
        raise ValueError("请核对操作和目标")


def serve():
    with Library(sys.argv[1]) as library:
        from .traits.jobs import background
        stop_worker = background(library)
        session = SoundSession(library, sys.argv[2] if len(sys.argv) > 2 else None)
        from .capture import Capture
        from .traits.session import TraitSession
        traits = TraitSession(library, sound=session)
        capture = Capture(library)
        from .discovery.session import Discovery
        discovery = Discovery(library, traits)
        session.discovery = capture.discovery = discovery
        routes = {**discovery.routes(), **traits.routes(), "recent_mobile": capture.recent_mobile,
                  "open_capture": capture.open, "capture_action": capture.action,
                  "search_capture": capture.search, "remember_text": capture.remember_text,
                  "open_sound": session.open, "stage_sound": session.stage,
                  "sound_audio": session.audio, "confirm_sound": session.confirm,
                  "read_sound_result": session.result, "close_sound": session.close,
                  "manage_sound": session.manage, "read_library": library.read,
                  "expire": session.expire}
        for line in sys.stdin:
            try:
                discovery.expire()
                capture.expire()
                traits.expire()
                call = json.loads(line)
                value = routes[call["name"]](**call["args"])
                reply = {"result": {"records": value} if isinstance(value, list) else value}
            except (LookupError, ValueError, SaveFailed) as error:
                reply = {"error": str(error)}
            except (OSError, sqlite3.Error, TypeError, AttributeError):
                reply = {"error": "请检查声音文件、库权限与输入后重试"}
            print(encode(reply), flush=True)
        stop_worker.set()


if __name__ == "__main__":
    serve()
