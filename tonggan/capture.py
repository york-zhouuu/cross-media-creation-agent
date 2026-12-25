"""Request-scoped collection in Codex. Originals and all their anchors commit together."""
import base64
import secrets
from time import monotonic

from . import excerpts, links, media
from .records import encode, now, ref, required, parse_timestamp

FILE_MAX = 16 * 1024 * 1024
MODES = {"qq", "image", "text", "pdf", "article"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def binary(raw, limit=FILE_MAX):
    require(isinstance(raw, str) and 0 < len(raw) <= (limit+2)//3*4, "文件为空或超过大小限制")
    try:
        return base64.b64decode(raw, validate=True)
    except ValueError as error:
        raise ValueError("文件传输不完整，请重新选择") from error


def make_asset(lib, at, mode, p, **fields):
    if "_collected_at" in p:
        fields.update(captured_via="mobile", collected_at=p["_collected_at"])
    row = lib._put("asset", dict(medium=mode, title=p.get("title") or None,
                   captured_at=p.get("captured_at") or None, location=p.get("location") or None,
                   **fields), at)
    return row


def anchors(lib, at, asset, positions):
    if not positions:
        lib._toggle(asset["id"], True, at)
        return [asset]
    rows = []
    for position in positions:
        row = lib._put("span", dict(asset=ref(asset), **position), at)
        lib._toggle(row["id"], True, at)
        rows.append(row)
    return rows


def qq(lib, at, p, check, target):
    if target:
        record = lib._resolve(target, editing=True)
        original = lib._resolve(record["asset"], "asset", editing=True) if record["kind"] == "span" else record
        require(original.get("medium") == "qq", "请选择已保存的 QQ 音乐标记")
        if p.get("refresh"):
            require(check and original["url"] == check["url"], "请重新检查原链接")
            return lib._put("link_check", dict(asset=ref(original), **check), at), []
        require(p.get("matched") is True and p.get("listened") is True, "请试听并确认是同一版本")
        audio = binary(p["audio"], 8*1024*1024)
        local = lib._asset(at, data=audio, title=p.get("local_title"), favorite=False)
        point = media.position(local, at_ms=p["local_ms"])
        row = anchors(lib, at, local, [point])[0]
        lib._put("alignment", dict(external=target, external_asset=ref(original),
                 local=ref(row), local_asset=ref(local), external_ms=record.get("at_ms"),
                 local_ms=p["local_ms"]), at)
        return local, [row]
    links.qq_url(p["url"])
    require(check and p["url"] == check["url"], "请先检查这一条链接")
    require(check["status"] != "unavailable", "链接已失效，请重新选择")
    require(check["status"] == "available" or p.get("keep_unknown") is True, "链接尚未核实，请先确认")
    asset = make_asset(lib, at, "qq", p, source="link", url=p["url"], link_check=check)
    positions = [] if p.get("at_ms") is None else [media.position(asset, at_ms=p["at_ms"])]
    return asset, anchors(lib, at, asset, positions)


def focus(lib, target, mode):
    referrer = lib._resolve(target, editing=True)
    asset = lib._resolve(referrer["asset"], "asset", editing=True) if referrer["kind"] == "span" else referrer
    require(asset.get("medium") == mode, "请核对原件与当前入口")
    return asset, referrer


def mark_existing(lib, at, asset, positions, current):
    return (anchors(lib, at, asset, positions) if positions else [current])


def image(lib, at, p, target):
    positions = []
    for box in p.get("regions", []):
        require(set(box) == {"x", "y", "w", "h"} and
                all(type(n) in (int, float) and 0 <= n <= 1 for n in box.values()) and
                box["w"] > 0 and box["h"] > 0 and box["w"]+box["x"] <= 1.000001 and
                box["h"]+box["y"] <= 1.000001, "圈选必须在原图内")
        positions.append({"region":box})
    if target:
        asset, current = focus(lib, target, "image")
        return asset, mark_existing(lib, at, asset, positions, current)
    source = p.get("source","file")
    require(source in ("file", "camera", "screenshot"), "请核对图片来源")
    if p.get("url"):
        links.web_url(p["url"])
    if p.get("captured_at"):
        parse_timestamp(p["captured_at"])
    point = p.get("video_ms")
    require(point is None or type(point) is int and point >= 0, "视频位置应为非负毫秒")
    require(p.get("mime") in ("image/jpeg", "image/png", "image/webp"), "请提供 PNG、JPEG 或 WebP")
    info = lib._file(binary(p["data"]), p["mime"])
    asset = make_asset(lib, at, "image", p, source=source, url=p.get("url") or None,
                       video_ms=point, **info)
    return asset, anchors(lib, at, asset, positions)


def words(lib, at, mode, p, target):
    pdf, text = None, ""
    if target:
        asset, current = focus(lib, target, mode)
        if mode == "pdf":
            pdf = lib.content(**ref(asset))
        else:
            text = asset["text"]
    elif mode == "pdf":
        pdf = binary(p["data"])
        info = lib._file(pdf, "application/pdf")
        asset = make_asset(lib, at, mode, p, source="file", **info)
    else:
        text = required(p.get("text"))
        require(len(text) <= 100000, "原文过长，请分段保留")
        if mode == "article":
            excerpts.article_url(p["url"])
        info = lib._file(text.encode(), "text/plain")
        asset = make_asset(lib, at, mode, p, source="text", text=text,
                           author="child" if mode=="text" else "external",
                           url=p["url"] if mode=="article" else None, **info)
    marks = excerpts.positions(p.get("marks", []), text, pdf, asset.get("pages"))
    if target:
        return asset, mark_existing(lib, at, asset, marks, current)
    if mode == "pdf" and "_collected_at" not in p:
        require(marks, "请先划选或手动摘录一段")
    return asset, anchors(lib, at, asset, marks)


def collect(lib, at, *, mode, payload, verification=None, target=None, collected_at=None):
    p = dict(payload)
    p.pop("_collected_at", None)
    if collected_at:
        require(target is None, "手机只能新增记录")
        p["_collected_at"] = collected_at
    if mode == "sound" and collected_at:
        info = lib._file(binary(p["data"], 8*1024*1024), "audio/wav")
        require(p.get("source") in ("recording","file"), "声音来源无效")
        asset = make_asset(lib, at, mode, p, source=p["source"], **info)
        positions = [media.position(asset, **p["position"])] if p.get("position") else []
        rows = anchors(lib, at, asset, positions)
    elif mode == "qq":
        asset, rows = qq(lib, at, p, verification, target)
    elif mode == "image":
        asset, rows = image(lib, at, p, target)
    elif mode in ("text", "article", "pdf"):
        asset, rows = words(lib, at, mode, p, target)
    else:
        raise ValueError("无法识别入口")
    if not rows:
        return dict(**target, refreshed=True)
    note_index = p.get("note_index", 0)
    require(type(note_index) is int and 0 <= note_index < len(rows), "请核对点评对象")
    refs = [ref(rows[note_index])]
    notes = []
    if p.get("note"):
        notes.append(ref(lib._express(at, text=required(p["note"]), sources=refs)))
    consent = p.get("transcribe", False)
    require(type(consent) is bool and (not consent or p.get("voice")), "请为这段口述单独确认转写")
    if p.get("voice"):
        voice = binary(p["voice"], 8*1024*1024)
        item = lib._message(None, voice)
        item.update(author="child", sources=lib._links(refs, at, "original"))
        if consent:
            item["auto_transcribe"] = True
        if mode == "image" and p.get("shutter_ms") is not None:
            point = p["shutter_ms"]
            require(asset["source"] == "camera" and not target and type(point) is int and
                    0 <= point < item["duration_ms"], "快门位置超出录音，请重录或移除声音")
            item["shutter_ms"] = point
        notes.append(ref(lib._put("expression", item, at)))
    primary = target if mode == "qq" and target else ref(rows[note_index])
    result = dict(**primary, asset=ref(asset), items=[ref(r) for r in rows], notes=notes)
    if collected_at:
        lib._put("mobile_arrival", dict(mode=mode, target=primary, collected_at=collected_at,
                                       asset=ref(asset), items=result["items"], notes=notes), at)
    return result


def details(lib, row):
    if row["kind"] not in ("asset", "span"):
        return {}
    asset = lib._resolve(row["asset"]) if row["kind"] == "span" else row
    result = {}
    if asset.get("medium") == "qq":
        checks = [r for r in lib._current("link_check") if r["asset"] == ref(asset)]
        result["verification"] = checks[-1] if checks else asset["link_check"]
    if asset.get("medium") == "qq" or asset.get("mime") == "audio/wav":
        related = []
        for item in lib._current("alignment"):
            if ref(row) in [item[k] for k in ("external", "local", "external_asset", "local_asset")]:
                if all(item[k]["id"] not in lib.blocked for k in ("external", "local", "external_asset", "local_asset")):
                    related.append(item)
        if related:
            result["alignments"] = related
    return result


class Capture:
    def __init__(self, lib):
        self.lib = lib
        self.pages = {}

    def expire(self):
        self.pages = {k: v for k,v in self.pages.items() if v["expires"] > monotonic()}

    def transcription(self, voice):
        from .traits.jobs import Jobs
        jobs = Jobs(self.lib)
        status = jobs.status(voice)
        if status["state"] == "disabled":
            return dict(status, detail="未启用离线处理，仍可回听原声。")
        try:
            root = jobs.transcript(voice)
        except LookupError:
            return dict(state="unavailable", detail="这段话的依据暂时无法查看。")
        if not root:
            return status
        if root["state"] != "current":
            return dict(state=root["state"], detail="转写已停用，仍可回听原声。")
        labels = [t["label"] for t in jobs.visible(voice) if ref(root) in t["derived_from"]]
        return dict(state="ready", text=root["label"], producer=root["producer"],
                    trait=ref(root), labels=labels)

    def open(self, mode, target=None, discovery_id=None, slot=0):
        self.expire()
        require(mode in MODES and len(self.pages)<100, "请核对入口或关闭已打开的页面")
        request_id = secrets.token_hex(16)
        state = dict(mode=mode, request_id=request_id, target=target, library=self.lib.root.name)
        if discovery_id:
            require(target is None, "请只传本次选择")
            opened = self.discovery.ticket(discovery_id).page(slot)
            require(opened["mode"] == mode, "记录和入口不匹配")
            self.pages[request_id] = dict(mode=mode, target=opened["target"], expires=monotonic()+1800,
                                          discovery=(discovery_id, slot))
            return dict(state, discovery=opened)
        if target:
            row, = self.lib.read("record", **target)
            asset = row.get("original", row)
            require(asset.get("medium") == mode, "记录和入口不匹配")
            state.update(record=row, original=asset,
                         items=self.lib.spans(**ref(asset)), notes=self.lib.expressions(**target))
            for note in state["notes"]:
                if note.get("mime") == "audio/wav":
                    note["transcription"] = self.transcription(ref(note))
        self.pages[request_id] = dict(mode=mode,target=target,expires=monotonic()+1800)
        return state

    def recent_mobile(self, limit=20):
        require(type(limit) is int and 1 <= limit <= 100, "请指定 1 至 100 条记录")
        rows = sorted(self.lib._current("mobile_arrival"),
                      key=lambda r: r["collected_at"], reverse=True)
        result = []
        for row in rows:
            try:
                original = self.lib._resolve(row["asset"])
                self.lib._resolve(row["target"])
            except LookupError:
                continue
            result.append(dict(mode=row["mode"], target=row["target"], asset=row["asset"],
                               title=original.get("title"), collected_at=row["collected_at"],
                               received_at=row["created_at"],
                               items=[i for i in row["items"] if i["id"] not in self.lib.blocked],
                               notes=[n for n in row["notes"] if n["id"] not in self.lib.blocked]))
            if len(result) == limit:
                break
        return result

    def remember_text(self, operation, text):
        return self.lib.save("write/"+required(operation), "bundle", mode="text", payload={"text":text})

    def search(self, query, include_full_text=False):
        from .traits.index import matching_targets
        with self.lib.db:
            self.lib.db.execute("BEGIN")
            return matching_targets(self.lib, query, include_full_text)

    def action(self, request_id, action, payload=None):
        self.expire()
        state = self.pages.get(request_id)
        require(state, "请求已过期或不属于当前会话")
        p = payload or {}
        if "discovery" in state:
            if action == "cancel":
                del self.pages[request_id]
                return dict(state="cancelled")
            ticket, slot = state["discovery"]
            return self.discovery.ticket(ticket).file(slot, action, p)
        mode, target = state["mode"], state["target"]
        if action == "result":
            return state.get("result", {"state":"pending"})
        stamp = media.digest(encode(p).encode())
        if "result" in state:
            require(state.get("stamp")==stamp and action==state["action"], "本次请求已经结束")
            return state["result"]
        if action == "cancel":
            result = dict(state="cancelled")
        elif action == "page" and mode == "pdf":
            if target:
                item = self.lib._resolve(target)
                data = self.lib.content(**item.get("asset", target))
            else:
                data = binary(p["data"])
            return excerpts.render(data, p["page"])
        elif action in ("transcript", "correct_transcript", "retry_transcript") and target:
            from .traits.session import TraitSession
            voice = p["target"]
            allowed = [ref(n) for n in self.lib.expressions(**target) if n.get("mime") == "audio/wav"]
            require(voice in allowed, "只能查看当前收藏的口述")
            if action == "correct_transcript":
                session = TraitSession(self.lib)
                current = self.transcription(voice)
                require(current.get("trait") == p["trait"] and p["trait"], "转写已更新，请重新查看")
                session.feedback(request_id + "/" + stamp, p["trait"], "correct", p["text"])
            elif action == "retry_transcript":
                require(self.lib.get(**voice).get("auto_transcribe") is True, "请先授权这段口述")
                TraitSession(self.lib).index.enqueue(voice, force=True)
            return self.transcription(voice)
        elif action == "file" and target:
            row, = self.lib.read("record", **target)
            asset = row.get("original", row)
            allowed = [ref(n) for n in self.lib.expressions(**target) if "sha256" in n]
            allowed.extend(a["local_asset"] for a in row.get("alignments", []))
            if "sha256" in asset:
                allowed.append(ref(asset))
            require(p["target"] in allowed, "不能读取未关联的文件")
            item = self.lib._resolve(p["target"])
            return dict(mime=item["mime"], data=base64.b64encode(self.lib.content(**ref(item))).decode())
        elif action == "verify" and mode == "qq":
            url = required(p["url"])
            state["verification"] = dict(url=url,status=links.probe(url),checked_at=now())
            return state["verification"]
        elif action == "save":
            saved = self.lib.save("capture/"+request_id, "bundle", mode=mode,
                                  payload=p, target=target, verification=state.get("verification"))
            result = dict(state="saved",record=saved)
        else:
            raise ValueError("不支持的操作")
        state.update(action=action,stamp=stamp,result=result)
        return result
