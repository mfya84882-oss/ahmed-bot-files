"""YouTube audio fetch without cookies: yt-dlp, tries several player clients. Optional YT_PROXY env."""
import os, re, json, time, urllib.request, urllib.parse

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
MAX_BYTES = 49 * 1024 * 1024
MAX_SECONDS = 1200
_inst = {"t": 0, "list": []}


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout)


def _instances():
    if time.time() - _inst["t"] < 1800 and _inst["list"]:
        return _inst["list"]
    out = []
    try:
        d = json.load(_get("https://api.invidious.io/instances.json?sort_by=health"))
        for _, i in d:
            if i.get("api") and i.get("type") == "https":
                out.append(i["uri"].rstrip("/"))
    except Exception:
        pass
    _inst.update(t=time.time(), list=out)
    return out


def _ytdlp(target, outdir):
    import yt_dlp
    last = None
    for client in (None, "android_vr", "web_embedded", "mweb", "tv"):
        opts = {
            "format": "bestaudio[ext=m4a]/bestaudio",
            "outtmpl": os.path.join(outdir, "song_%(id)s.%(ext)s"),
            "noplaylist": True, "quiet": True, "no_warnings": True,
            "socket_timeout": 30, "retries": 3,
        }
        if os.environ.get("YT_PROXY"):
            opts["proxy"] = os.environ["YT_PROXY"]
        if client:
            opts["extractor_args"] = {"youtube": {"player_client": [client]}}
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                info = y.extract_info(target, download=False)
                if "entries" in info:
                    info = info["entries"][0]
                if (info.get("duration") or 0) > MAX_SECONDS:
                    raise ValueError("الأغنية طويلة (أكتر من 20 دقيقة)")
                info = y.extract_info(info["webpage_url"], download=True)
                return y.prepare_filename(info), info.get("title", ""), info.get("duration")
        except ValueError:
            raise
        except Exception as e:
            last = e
    raise last


def _http(url, data=None, timeout=60):
    import urllib.request
    h = {"User-Agent": UA, "X-Client-Name": "telegram-music-bot"}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=timeout)


def _video_url(q):
    """رابط يوتيوب من اسم أو رابط (البحث بصفحة النتائج، من غير حساب)."""
    if q.startswith("http"):
        return q
    import urllib.parse
    r = urllib.request.Request(
        "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q),
        headers={"User-Agent": UA, "Accept-Language": "en"})
    html = urllib.request.urlopen(r, timeout=15).read().decode("utf-8", "ignore")
    ids = re.findall(r'"videoId":"([\w-]{11})"', html)
    if not ids:
        raise RuntimeError("no search result")
    return "https://www.youtube.com/watch?v=" + ids[0]


def _save(url, outdir, name, timeout=90):
    """ينزل الملف بحد 49MB ويتأكد إنه صوت حقيقي مش صفحة HTML."""
    path = os.path.join(outdir, name)
    size = 0
    head = b""
    with _http(url, timeout=timeout) as r, open(path, "wb") as fh:
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            if not head:
                head = b[:12]
            size += len(b)
            if size > MAX_BYTES:
                break
            fh.write(b)
    ok = size > 50000 and size <= MAX_BYTES and (
        head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
        or head[4:8] == b"ftyp" or head[:4] in (b"OggS", b"\x1aE\xdf\xa3", b"RIFF"))
    if not ok:
        os.remove(path)
        raise ValueError("الملف كبير على تليجرام" if size > MAX_BYTES else "bad audio")
    return path


def _external(q, outdir):
    """خدمات خارجية بتنزل من سيرفراتها (مش من IP الاستضافة)."""
    vurl = _video_url(q)
    vid = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", vurl)
    vid = vid.group(1) if vid else str(int(time.time()))
    last = None
    # 1) samplecut: 10 طلبات كل 10 دقايق لكل IP، من غير مفتاح
    try:
        j = json.load(_http("https://api.samplecut.app/v1/downloads", {"url": vurl}, 120))
        dur = j.get("track_duration_sec") or 0
        if dur > MAX_SECONDS:
            raise ValueError("الأغنية طويلة (أكتر من 20 دقيقة)")
        p = _save(j["download_url"], outdir, "song_%s.mp3" % vid)
        return p, j.get("title") or q, int(dur) or None
    except ValueError as e:
        if "طويلة" in str(e) or "كبير" in str(e):
            raise
        last = e
    except Exception as e:
        last = e
    # 2) cobalt instance (طرف تالت، بيتغير): احتياطي
    try:
        j = json.load(_http("https://dwnld.nichind.dev/", {"url": vurl, "downloadMode": "audio"}, 40))
        if j.get("status") in ("tunnel", "redirect") and j.get("url"):
            p = _save(j["url"], outdir, "song_%s.mp3" % vid)
            t = os.path.splitext(j.get("filename") or q)[0]
            return p, t, None
    except ValueError as e:
        if "كبير" in str(e):
            raise
        last = e
    except Exception as e:
        last = e
    raise last or RuntimeError("external failed")


def fetch_audio(query_or_url, outdir="."):
    """Returns (path, title, duration). yt-dlp clients first, then external services."""
    target = query_or_url if query_or_url.startswith("http") else "ytsearch1:" + query_or_url
    try:
        return _ytdlp(target, outdir)
    except ValueError:
        raise
    except Exception as e1:
        try:
            return _external(query_or_url, outdir)
        except ValueError:
            raise
        except Exception as e2:
            raise RuntimeError("يوتيوب رافض السيرفر دلوقتي والخدمات الاحتياطية مش شغالة، جرب كمان شوية. (%s)" % str(e2)[:60])
