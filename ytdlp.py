# Resolver lagu/video pakai API nexray.
# Query judul ATAU link -> metadata + direct download_url (mp3/mp4). URL ini
# langsung dilempar ke MediaStream (py-tgcalls baca via ffmpeg), gak perlu yt-dlp.
#
#   audio: /downloader/ytplay?q=<judul>
#   video: /downloader/ytplayvid?q=<judul>

from urllib.parse import quote

import aiohttp

API_BASE = "https://api.nexray.eu.cc/downloader"

_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


class Track:
    def __init__(self, title, url, duration, uploader, thumbnail, requested_by):
        self.title = title
        self.url = url  # DIRECT download_url (mp3/mp4) — dipakai MediaStream
        self.duration = duration
        self.uploader = uploader
        self.thumbnail = thumbnail
        self.requested_by = requested_by


async def resolve(query: str, requested_by: str, is_video: bool) -> Track:
    endpoint = "ytplayvid" if is_video else "ytplay"
    url = f"{API_BASE}/{endpoint}?q={quote(query.strip())}"

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": _UA}) as s:
        async with s.get(url) as resp:
            if resp.status != 200:
                raise RuntimeError(f"API status {resp.status}")
            data = await resp.json(content_type=None)

    if not data.get("status") or "result" not in data:
        raise RuntimeError("gak ketemu / API error")
    r = data["result"]
    dl = r.get("download_url")
    if not dl:
        raise RuntimeError("download_url kosong")

    return Track(
        title=r.get("title", "Unknown"),
        url=dl,
        duration=int(r.get("seconds") or 0),
        uploader=r.get("channel", ""),
        thumbnail=r.get("thumbnail", ""),
        requested_by=requested_by,
    )


def fmt_duration(sec: int) -> str:
    if not sec or sec < 0:
        return "live/?"
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
