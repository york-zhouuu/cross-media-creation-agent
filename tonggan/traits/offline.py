"""Local speech recognition. Only the installer downloads anything."""
import io
import json
from pathlib import Path
import subprocess
import sys
import wave

ROOT = Path(__file__).resolve().parents[2] / ".tonggan"
PYTHON = ROOT / "asr/bin/python"
MODEL = ROOT / "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
VERSION = "sensevoice-int8-20240717/sherpa-onnx-1.13.3"


class SpeechUnavailable(Exception):
    """Only fixed, non-sensitive messages may be shown to the user."""


def transcribe(wav):
    if not all(path.is_file() for path in (PYTHON, MODEL / "model.int8.onnx", MODEL / "tokens.txt")):
        raise SpeechUnavailable("电脑还没安装离线转写。安装后可以重试，原声可回听。")
    try:
        result = subprocess.run(
            [str(PYTHON), "-I", str(Path(__file__).resolve())],
            input=wav, capture_output=True, timeout=90, check=True,
        )
        text = json.loads(result.stdout)["text"].strip()
        if not text or not any(ch.isalnum() for ch in text):
            raise SpeechUnavailable("没听清这段话。可以回听原声，补一句文字或重新录音。")
        if len(text) > 8000:
            raise SpeechUnavailable("这段话太长，请回听后补一句文字。")
        return dict(text=text, version=VERSION)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, AttributeError, TypeError):
        raise SpeechUnavailable("离线识别未完成。可以重试、回听原声或补一句文字。") from None


def recognize(data):
    # Run in the isolated interpreter. Do not load native inference code in the library worker.
    import numpy as np
    import sherpa_onnx

    with wave.open(io.BytesIO(data)) as wav:
        rate, channels = wav.getframerate(), wav.getnchannels()
        if wav.getsampwidth() != 2 or channels not in (1, 2) or wav.getnframes() > 180 * rate:
            raise ValueError("unsupported recording")
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        samples = pcm.astype(np.float32).reshape(-1, channels).mean(axis=1) / 32768
    if len(samples) < rate // 4 or np.max(np.abs(samples)) < 0.003:
        return ""
    recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=str(MODEL / "model.int8.onnx"), tokens=str(MODEL / "tokens.txt"),
        language="zh", use_itn=True, num_threads=2, debug=False,
    )
    pieces = []
    while len(samples):
        end = len(samples)
        if end > 28 * rate:
            # Choose a quiet 100 ms boundary in seconds 20–25 for longer takes.
            step = rate // 10
            window = samples[20 * rate : 20 * rate + 50 * step].reshape(50, step)
            end = 20 * rate + int(np.argmin(np.mean(window ** 2, axis=1))) * step + step // 2
        part, samples = samples[:end], samples[end:]
        if np.max(np.abs(part)) < 0.003:
            continue
        stream = recognizer.create_stream()
        stream.accept_waveform(rate, part)
        recognizer.decode_stream(stream)
        pieces.append(stream.result.text.strip())
    return "".join(pieces)


if __name__ == "__main__":
    print(json.dumps({"text": recognize(sys.stdin.buffer.read())}))
