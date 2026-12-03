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


def fetch_audio(query_or_url, outdir="."):
    """Returns (path, title, duration). Raises on total failure."""
    target = query_or_url if query_or_url.startswith("http") else "ytsearch1:" + query_or_url
    try:
        return _ytdlp(target, outdir)
    except ValueError:
        raise
    except Exception as e:
        raise RuntimeError("يوتيوب رافض السيرفر دلوقتي، جرب كمان شوية. (%s)" % str(e)[:80])
