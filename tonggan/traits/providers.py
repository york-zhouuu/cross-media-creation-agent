"""Explicit model requests and shared publication. The queue never invokes a host adapter."""

import base64
import json
import os
import subprocess
from pathlib import Path

from ..records import encode, required
from .index import inputs, normalize, trait
from . import offline
from .language import concepts


class LocalProvider:
    """Executable contract: one JSON request on stdin and one JSON object on stdout."""

    def __init__(self):
        self.program = os.environ.get("TONGGAN_LOCAL_TRAIT_PROVIDER")

    def __call__(self, task, data):
        if task == "transcribe" and not self.program:
            return offline.transcribe(base64.b64decode(data["wav_base64"]))
        if not self.program or not Path(self.program).is_absolute():
            raise LookupError("本机未配置模型")
        result = subprocess.run(
            [self.program],
            input=encode(dict(task=task, **data)),
            capture_output=True,
            timeout=90,
            text=True,
            check=True,
            env={"PATH": os.environ.get("PATH", ""), "HOME": str(Path.home())},
        )
        if len(result.stdout) > 64000:
            raise ValueError("模型输出过长")
        return json.loads(result.stdout)


def analyze(index, target, task, provider, authorized=False):
    """Only the selected quote/clip leaves the library, never metadata or neighbouring records."""
    row, _ = inputs(index.lib, target)
    if task not in ("transcribe", "interpret"):
        raise ValueError("请选择转写或解读")
    if authorized is not True:
        return {"state": "denied", "detail": "需要明确授权这次处理"}
    if task == "transcribe":
        if row["kind"] != "expression" or row.get("mime") != "audio/wav":
            raise ValueError("请指定口述表达")
        previous = index.transcript(target)
        if previous and (previous["producer"] == "child" or previous["state"] != "current"):
            return dict(state="denied", detail="已纠正或否定过这段转写，请保留个人决定。")
        payload = {"wav_base64": base64.b64encode(index.lib.content(**target)).decode()}
    else:
        text = row.get("excerpt") or row.get("text")
        if not text:
            return {"state": "unavailable", "detail": "此对象没有可解读的文字"}
        payload = {"text": text}
    try:
        result = provider(task, payload)
        version = required(result["version"])[:128]
        label = required(result["text"]).strip()
        if len(label) > 8000:
            raise ValueError("模型输出过长")
    except offline.SpeechUnavailable as error:
        return {"state": "unavailable", "detail": str(error)}
    except (ValueError, TypeError, LookupError, OSError, subprocess.SubprocessError):
        return {"state": "unavailable", "detail": "本地处理未配置、失败或返回无效内容，原件仍可读取"}
    if task == "interpret":
        return dict(state="candidate", label=label, method_version=version)
    with index.db:
        index.db.execute("BEGIN IMMEDIATE")
        previous = index.transcript(target)
        if previous and (previous["producer"] == "child" or previous["state"] != "current"):
            return dict(state="denied", detail="已纠正或否定过这段转写，请保留个人决定。")
        root = publish_transcript(index, target, label, version, "use")
        index.db.execute(
            "UPDATE trait_jobs SET state='ready',detail='已授权本地转写',token=NULL,lease=NULL "
            "WHERE owner=? AND target=? AND version=?",
            (index.owner, target["id"], target["version"]),
        )
    return dict(state="ready", transcript=root, producer="model")


def publish_transcript(index, target, text, version, stage, *, correction_of=None):
    """Publish root and terms atomically. Keep recording, speaker, and text producer distinct."""
    row, _ = inputs(index.lib, target)
    label = required(text).strip()
    if row.get("mime") != "audio/wav" or row["kind"] != "expression" or len(label) > 8000:
        raise ValueError("请核对口述与转写长度")
    evidence = dict(source=target, author=row["author"], text=label, transcript=True)
    if correction_of:
        evidence["correction_of"] = correction_of
    transcript = trait(label, "transcription", [evidence], method_version=version,
                       producer="child" if correction_of else "model")
    (root,) = index.publish(target, [transcript], family="transcript", stage=stage, replace=True)
    results = []
    if index.state(target, label) == "current":
        for observation in concepts(label, row["author"], kind="expression", transcript=True):
            if normalize(observation["label"]) != normalize(label):
                results.append(dict(observation, derived_from=[root]))
    index.publish(target, results, family="transcript_terms", stage=stage, replace=True)
    return root
