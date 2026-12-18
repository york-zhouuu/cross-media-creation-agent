"""Local handoff. Only a caller with explicit Ardot readback may supply evidence."""
from .store import field, find, item_at, need, now, ref, rhythm, uid


def prepare(store, ids, intent="", mode="audio", target="", versions=None):
    need(isinstance(ids, list) and ids and len(set(ids)) == len(ids), "请选择不同的灵感")
    target = field(target, 500)
    need(not target or target.startswith("https://ardot.tencent.com/file/"), "请使用 Ardot 文件或节点链接")
    with store.transaction(True) as data:
        selected = [find(data["items"], key) for key in ids]
        if versions is not None:
            need(versions == [r["version"] for r in selected], "素材版本已更新，请刷新后重新选择")
        sources = []
        for row in selected:
            if "file" in row:
                store.file(row)
            s = ref(row)
            if row["type"] == "music":
                plan = rhythm.preview(store.catalog, row["id"], mode)
                s.update(purpose="spacing", basis=plan["basis"], centers=plan["centers"],
                         onsets_ms_in_clip=plan["onsets_ms_in_clip"], mode=mode)
            elif row["type"] == "image":
                s.update(purpose="palette" if row.get("colors") else "reference",
                         colors=row.get("colors", []))
            else:
                s.update(purpose="prompt")
            sources.append(s)
        need(sum(r["purpose"] == "spacing" for r in sources) <= 1, "一次先选一段主节奏，其余可换搭配")
        task = dict(id=uid("task"), created_at=now(), intent=field(intent, 500), target=target,
                    sources=sources, status="preview", events=[])
        data["tasks"].insert(0, task)
        return task


def describe(data, tid):
    task = find(data["tasks"], tid)
    return {**task, "materials":[item_at(data,s["id"],s["version"]) for s in task["sources"]],
            "current_versions":{s["id"]:item_at(data,s["id"])["version"] for s in task["sources"]}}


def _key(ev, name):
    return field(ev.get(name, ""), 200, True)


def _objects(ids):
    need(isinstance(ids, list) and ids and all(isinstance(x,str) and x.strip() for x in ids)
         and len(ids) == len(set(ids)), "回读节点必须非空且不能重复")
    return ids


def receipt(store, tid, event):
    """Append only local records. The CLI never connects to Ardot or authenticates a statement."""
    with store.transaction(True) as data:
        task = find(data["tasks"], tid)
        eid = _key(event,"event_id")
        duplicate = next((e for e in task["events"] if e["data"]["event_id"] == eid), None)
        if duplicate:
            need(duplicate["data"] == event, "同一事件 ID 的内容发生变化")
            return task
        state, old = event.get("status"), task["status"]
        verified = task.get("verified")
        need(state in ("pending","inserted","reopened","unavailable","removed","undone"),"不支持的状态")
        need(old not in ("removed","undone"),"这次应用已结束，请另建任务")
        need(_key(event,"evidence"),"请提供回读依据")
        target={k:_key(event,k) for k in ("file_id","page_id","original_id")}
        if task["target"]:
            from urllib.parse import parse_qs, urlsplit
            address=urlsplit(task["target"])
            need(address.path.split("/")[2]==target["file_id"],"实际文件与预览目标不一致")
            node=parse_qs(address.query).get("node_id")
            need(not node or node==[target["original_id"]],"目标节点与预览链接不一致")
        need(task.get("binding",target)==target, "目标文件或节点已改变，请新建任务")
        task["binding"]=target
        if state=="pending":
            need(not verified, "已核实的操作不能降回待核实")
        elif state=="inserted":
            need(not verified and old in ("preview","pending","unavailable"), "此前已记录应用，重开后请用 reopened")
            used=_objects(event.get("used_ids"))
            available={r["id"]:r for r in task["sources"]}
            need(all(k in available for k in used),"引用超出已选范围")
            ids=_objects(event.get("node_ids"))
            need(target["original_id"] not in ids and event.get("original_preserved") is True,
                 "原件必须保留，不能当作新增副本")
            need(event.get("layout_checked") is True,"先核对回读位置和顺序")
            for key in used:
                s=available[key]
                if s["purpose"]=="spacing":
                    need(len(ids)==len(s["centers"]),"回读数量不匹配，请按 pending 记录并查证")
            # Re-sending the same delivery under another task must not duplicate verified uses.
            for t in data["tasks"]:
                if t.get("binding",{}).get("file_id")==target["file_id"]:
                    overlap=set(t.get("verified",{}).get("node_ids",[])) & set(ids)
                    need(not overlap, "副本已有使用记录，请按原操作查证")
            task["verified"]={**target,"node_ids":ids,"used_ids":used,"at":now()}
        elif state=="reopened":
            need(verified and set(_objects(event.get("node_ids")))==set(verified["node_ids"]),
                 "尚未确认插入，或重开节点不一致")
        elif state in ("removed","undone"):
            need(verified and event.get("confirmed") is True,"不能根据无权限或查不到推断删除")
        task["events"].append({"at":now(),"data":event})
        task["status"]=state
        return task


def relations(data, key):
    """Return direct references, derived ideas, co-use and historical uses separately."""
    root = find(data["items"], key)
    result = {"sources":root.get("refs",[]),"ideas":[],"uses":[],"history":[],"together":[]}
    paths={key:[key]}
    for item in reversed(data["items"]):
        refs = [r["id"] for r in item.get("refs",[])]
        seen=[k for k in refs if k in paths]
        if seen:
            path=min((paths[k] for k in seen),key=len)
            paths[item["id"]]=path+[item["id"]]
            result["ideas"].append({"id":item["id"],"path":paths[item["id"]]})
        if key in refs:
            result["together"].extend({"id":k,"via":item["id"]} for k in refs if k!=key)
    for t in data["tasks"]:
        verified=t.get("verified")
        if not verified:
            continue
        used=verified["used_ids"]
        linked=[k for k in used if k in paths]
        if not linked:
            continue
        path=min((paths[k] for k in linked),key=len)
        current=t["status"] in ("inserted","reopened")
        result["uses" if current else "history"].append(
            {"task":t["id"],"file_id":verified["file_id"],"path":path,"status":t["status"]})
        if key in used and current:
            result["together"].extend({"id":k,"via":t["id"]} for k in used if k!=key)
    return result


def lookup(data,file_id,node_id=None):
    return [t for t in data["tasks"] if t.get("verified",{}).get("file_id")==file_id and
            (not node_id or node_id in t["verified"]["node_ids"])]
