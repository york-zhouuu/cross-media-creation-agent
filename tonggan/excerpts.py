"""Local PDF rendering and exact, versioned excerpt coordinates."""
import base64
import os
import re
import shutil
import subprocess
from urllib.parse import parse_qs

from . import links
from .records import required


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(tool, args, data):
    executable = shutil.which(tool, path=os.environ.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin")
    if not executable:
        raise ValueError("PDF 处理需要本机安装 Poppler")
    try:
        r = subprocess.run([executable, *args], input=data, capture_output=True, timeout=8,
                           env={**os.environ, "LC_ALL": "C"})
    except subprocess.TimeoutExpired as exc:
        raise ValueError("处理超时，请试较小的 PDF") from exc
    require(not r.returncode, "PDF 无法读取，请检查页码、文件或密码保护")
    return r.stdout


def pages(data):
    require(data[:1024].find(b"%PDF-") >= 0, "请选择 PDF 文件")
    meta = run("pdfinfo", ["-"], data)
    matched = re.search(rb"^Pages:\s+(\d+)", meta, re.M)
    require(matched and int(matched[1]) > 0, "无法识别 PDF 页数")
    return int(matched[1])


def page_text(data, page):
    try:
        raw = run("pdftotext", ["-f", str(page), "-l", str(page), "-layout", "-nopgbrk",
                               "-enc", "UTF-8", "-", "-"], data)
    except ValueError:
        return ""
    return raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n").rstrip()


class InvalidPage(ValueError):
    def __init__(self, count):
        super().__init__("请选择有效页码")
        self.count = count


def validate_page(page, count):
    if type(page) is not int or not 1 <= page <= count:
        raise InvalidPage(count)


def render(data, page):
    count = pages(data)
    validate_page(page, count)
    png = run("pdftoppm", ["-f", str(page), "-l", str(page), "-singlefile",
                           "-scale-to", "1250", "-png", "-"], data)
    require(png.startswith(b"\x89PNG"), "无法预览这一页")
    return dict(page=page, pages=count, text=page_text(data, page),
                png=base64.b64encode(png).decode())


def article_url(url):
    p = links.web_url(url)
    require(p.hostname == "mp.weixin.qq.com" and
            (re.fullmatch(r"/s/[\w-]+/?", p.path) or
             p.path == "/s" and {"__biz","mid"} <= parse_qs(p.query).keys()),
            "请粘贴微信公众号文章的原链接")


def positions(items, text, pdf=None, count=None):
    cache, result = {}, []
    require(isinstance(items,list) and len(items) <= 100, "请分批保存摘录")
    for item in items:
        quote = required(item.get("excerpt"))
        mark = dict(excerpt=quote, manual=item.get("manual") is True)
        if pdf is not None:
            number = item.get("page")
            validate_page(number, count)
            mark["page"] = number
            if not mark["manual"]:
                if number not in cache:
                    cache[number] = page_text(pdf, number)
                text = cache[number]
        if mark["manual"]:
            require(pdf is not None, "仅 PDF 支持手动摘录")
        else:
            start, end = item["start"], item["end"]
            require(type(start) is int and type(end) is int and 0 <= start < end <= len(text)
                    and text[start:end] == quote, "摘录与原文不一致，请重新划选")
            mark.update(start=start, end=end)
        result.append(mark)
    return result
