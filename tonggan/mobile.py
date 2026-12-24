"""Import one confirmed, decrypted phone submission into the selected local library."""
from datetime import timezone
import json
import re
import sys

from .capture import require, MODES
from .excerpts import InvalidPage
from .records import Library, encode, ref, parse_timestamp


def receive(lib, device, submission, entry):
    require(all(re.fullmatch("[0-9a-f]{32}", key) for key in (device, submission)), "无效交接标识")
    require(entry["schema"] == 1 and entry["mode"] in MODES | {"sound"}, "未知采集类型")
    mode, payload = entry["mode"], entry["payload"]
    require(isinstance(payload, dict), "无效采集内容")
    stamp = parse_timestamp(entry["collectedAt"])
    require(stamp.tzinfo is not None, "采集时间缺少时区")
    collected = stamp.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    for field in ("title", "note", "text", "location", "url", "captured_at"):
        require(payload.get(field) is None or isinstance(payload[field], str), "素材字段格式有误")
    if payload.get("captured_at"):
        parse_timestamp(payload["captured_at"])
    # A forwarded URL has not been verified by the desktop. Never fetch an address on import.
    verification = None
    if mode == "qq":
        verification = dict(url=payload["url"], status="unknown", checked_at=None)
    result = lib.save("phone/"+device+"/"+submission, "bundle", mode=mode, payload=payload,
                      verification=verification, collected_at=collected)
    original = lib._resolve(result["asset"])
    require(original["collected_at"] == collected, "采集时间不一致")
    if "sha256" in original:
        lib.content(**ref(original))
    for target in result["items"]:
        row = lib._resolve(target)
        require(row.get("asset", ref(row)) == result["asset"], "原件不匹配")
    for target in result["notes"]:
        row = lib._resolve(target)
        require(ref(row["sources"][0]) == ref(result), "点评目标不匹配")
        if "sha256" in row:
            lib.content(**target)
    return ref(result)


if __name__ == "__main__":
    with Library(sys.argv[1]) as library:
        try:
            print(encode(receive(library, **json.load(sys.stdin))))
        except InvalidPage as error:
            print(encode({"pages": error.count}))
            sys.exit(42)
