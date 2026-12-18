"""Only public QQ Music song/share URLs are probed. No login state or audio requests."""
from html import unescape
import http.client
import re
from urllib.parse import parse_qs, urljoin, urlsplit

HOSTS = {"y.qq.com", "i.y.qq.com", "i2.y.qq.com", "c.y.qq.com"}
SONG = re.compile(r"/(?:n/ryqq(?:_v2)?/songDetail|a/song|n/yqq/song)/[A-Za-z0-9]+(?:\.html)?/?$")


def web_url(url):
    if not isinstance(url, str) or len(url) > 4096 or re.search(r"[\s\\\x00-\x1f]", url):
        raise ValueError("请粘贴完整的网页链接")
    p = urlsplit(url)
    if p.scheme not in ("https", "http") or not p.hostname or p.username is not None or p.port not in (None, 443):
        raise ValueError("请核对网页地址")
    return p


def qq_url(url):
    p = web_url(url)
    q = parse_qs(p.query)
    song = p.path in ("/v8/playsong.html", "/n/ryqq/songDetail", "/n2/m/share/details/song.html",
                      "/n3/other/pages/playsong/index.html")
    share = p.path in ("/base/fcgi-bin/u", "/base/fcgi-bin/u/") and q.get("__")
    if p.hostname not in HOSTS or not (SONG.fullmatch(p.path) or share or
                                      (song and any(q.get(k) for k in ("songmid", "songid", "id")))):
        raise ValueError("请粘贴 QQ 音乐的单曲或分享链接")
    return p


def fetch(p):
    conn = http.client.HTTPSConnection(p.hostname, timeout=4)
    try:
        path = p.path + ("?" + p.query if p.query else "")
        conn.request("GET", path, headers={"User-Agent": "Tonggan/1.0", "Accept": "text/html"})
        reply = conn.getresponse()
        return reply.status, reply.getheader("Location"), reply.read(262144).decode("utf-8", "replace")
    finally:
        conn.close()


def probe(url, request=fetch):
    p = qq_url(url)
    for _ in range(4):
        try:
            code, redirect, html = request(p)
            if code in (301, 302, 303, 307, 308) and redirect:
                p = qq_url(urljoin(p.geturl(), redirect))
                continue
        except (http.client.HTTPException, OSError, ValueError, UnicodeError):
            return "unknown"
        if code in (404, 410):
            return "unavailable"
        if code != 200:
            return "unknown"
        match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        title = unescape(match.group(1)).strip() if match else ""
        if re.search("歌曲不存在|歌曲已下架|页面不存在|链接已失效|404 Not Found", title):
            return "unavailable"
        if re.search("登录|验证|访问受限|安全检查|请打开", title):
            return "unknown"
        if (re.search(r'<meta[^>]+og:type[^>]+music.song', html, re.I)
                or re.search(r'"songmid"\s*:\s*"[a-zA-Z0-9]+"', html, re.I)
                or re.search(r'.+\s+-\s+.+\s+-\s+QQ音乐', title)):
            return "available"
        return "unknown"
    return "unknown"
