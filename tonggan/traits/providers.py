"""Host-configured adapters only. Never invoke them from the queue or a search."""

import base64
import json
import os
import subprocess
from pathlib import Path

from ..records import encode, required
from .index import inputs, trait
from .language import concepts


class LocalProvider:
    """Executable contract: one JSON request on stdin and one JSON object on stdout."""

    def __init__(self):
        self.program = os.environ.get("TONGGAN_LOCAL_TRAIT_PROVIDER")

    def __call__(self, task, data):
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
    except (ValueError, TypeError, LookupError, OSError, subprocess.SubprocessError):
        return {"state": "unavailable", "detail": "本地处理未配置、失败或返回无效内容，原件仍可读取"}
    if task == "interpret":
        return dict(state="candidate", label=label, method_version=version)
    evidence = [dict(source=target, author=row["author"], text=label, transcript=True)]
    transcript = trait(label, "transcription", evidence, producer="model", method_version=version)
    with index.db:
        index.db.execute("BEGIN IMMEDIATE")
        (root,) = index.publish(target, [transcript], family="transcript", stage="use", replace=True)
        results = []
        for observation in concepts(label, row["author"], kind="expression", transcript=True):
            if observation["label"] != label:
                results.append(dict(observation, derived_from=[root]))
        index.publish(target, results, family="transcript_terms", stage="use", replace=True)
        index.db.execute(
            "UPDATE trait_jobs SET state='ready',detail='已授权本地转写',token=NULL,lease=NULL "
            "WHERE owner=? AND target=? AND version=?",
            (index.owner, target["id"], target["version"]),
        )
    return dict(state="ready", transcript=root, producer="model")
