"""Install the optional Mandarin recognizer and its test fixture under the ignored project directory."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import venv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tonggan.traits.offline import MODEL, PYTHON, ROOT, transcribe

URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{MODEL.name}.tar.bz2"
SHA256 = "7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e"


def install(archive):
    if sys.version_info[:2] < (3, 11):
        raise SystemExit("请用 Python 3.11 或 3.12 运行安装脚本")
    ROOT.mkdir(exist_ok=True)
    if not PYTHON.is_file():
        venv.create(ROOT / "asr", with_pip=True, symlinks=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "--only-binary=:all:",
                    "sherpa-onnx==1.13.3", "numpy==2.3.5", "imageio-ffmpeg==0.8.2"], check=True)
    ffmpeg = subprocess.check_output([str(PYTHON), "-I", "-c",
        "import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())"], text=True).strip()
    binary = PYTHON.with_name("ffmpeg")
    if not binary.exists() and Path(ffmpeg).is_file():
        binary.symlink_to(ffmpeg)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        if not archive:
            archive = Path(tmp) / "model.tar.bz2"
            with urllib.request.urlopen(URL, timeout=120) as response, archive.open("wb") as output:
                shutil.copyfileobj(response, output)
        with archive.open("rb") as raw:
            if hashlib.file_digest(raw, "sha256").hexdigest() != SHA256:
                raise SystemExit("离线模型校验失败，请重新下载")
        with tarfile.open(archive) as bundle:
            for name in ("model.int8.onnx", "tokens.txt", "LICENSE", "test_wavs/zh.wav"):
                item = bundle.getmember(f"{MODEL.name}/{name}")
                if not item.isfile():
                    raise SystemExit("模型文件无效")
                dest = MODEL / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                part = Path(tmp) / dest.name
                with bundle.extractfile(item) as data, part.open("wb") as output:
                    shutil.copyfileobj(data, output)
                part.replace(dest)
    result = transcribe((MODEL / "test_wavs/zh.wav").read_bytes())
    print("普通话样例识别完成", result["text"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="本地已有的原版模型压缩包")
    install(parser.parse_args().archive)
