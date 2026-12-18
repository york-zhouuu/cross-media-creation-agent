"""负责本地原件校验和按同一时间轴回读 PCM WAV。"""
import hashlib
import io
import wave


def digest(data):
    return hashlib.sha256(data).hexdigest()


def describe(data, mime):
    if not isinstance(data, bytes) or not data:
        raise ValueError("请提供非空文件")
    info = dict(sha256=digest(data), mime=mime)
    if mime == "audio/wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wav:
                frames, rate = wav.getnframes(), wav.getframerate()
                width, channels = wav.getsampwidth(), wav.getnchannels()
                if width != 2 or channels not in (1, 2) or rate < 1000 or frames * 1000 < rate:
                    raise ValueError("需要可定位的单声道或双声道 16 位 PCM WAV")
                if len(wav.readframes(frames)) != frames * width * channels:
                    raise ValueError("音频数据不完整")
                info["duration_ms"] = frames * 1000 // rate
        except (wave.Error, EOFError) as error:
            raise ValueError("无法读取 WAV") from error
    elif mime == "application/pdf":
        from .excerpts import pages
        info["pages"] = pages(data)
    elif mime == "text/plain":
        data.decode("utf-8")
    elif not {"image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
              "image/jpeg": data.startswith(b"\xff\xd8\xff"),
              "image/webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP"}.get(mime):
        raise ValueError("原件格式不支持或文件内容不符")
    return info


def position(asset, *, at_ms=None, start_ms=None, end_ms=None):
    duration = asset.get("duration_ms")
    if duration is None and asset["source"] != "link":
        raise ValueError("该素材没有时间轴")
    if at_ms is not None:
        if (type(at_ms) is not int or at_ms < 0 or start_ms is not None or end_ms is not None
                or (duration is not None and at_ms >= duration)):
            raise ValueError("请指定一个有效的时间点")
        return {"at_ms": at_ms}
    if (duration is None or type(start_ms) is not int or type(end_ms) is not int
            or not 0 <= start_ms < end_ms <= duration):
        raise ValueError("请在可读音轨内指定有效的起止毫秒")
    return {"start_ms": start_ms, "end_ms": end_ms}


def clip(data, start_ms, end_ms):
    out = io.BytesIO()
    with wave.open(io.BytesIO(data), "rb") as wav, wave.open(out, "wb") as part:
        rate = wav.getframerate()
        first, last = (t * rate // 1000 for t in (start_ms, end_ms))
        wav.setpos(first)
        part.setparams(wav.getparams())
        part.writeframes(wav.readframes(last - first))
    return out.getvalue()
