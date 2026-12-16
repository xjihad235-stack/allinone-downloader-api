from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import asyncio
import re
from typing import Optional

app = FastAPI(title="All-in-One Downloader API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TIMEOUT = 25.0
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

# ---------------- Platform detector ----------------
def detect_platform(url: str) -> str:
    u = url.lower()
    if "terabox" in u or "4funbox" in u or "1024tera" in u or "mirrobox" in u or "nephobox" in u:
        return "terabox"
    if "twitter.com" in u or "x.com" in u or "t.co" in u:
        return "twitter"
    if "instagram.com" in u:
        return "instagram"
    if "facebook.com" in u or "fb.watch" in u or "fb.com" in u:
        return "facebook"
    if "tiktok.com" in u:
        return "tiktok"
    if "youtube.com" in u or "youtu.be" in u:
        return "youtube"
    if "xhamster" in u:
        return "xhamster"
    if "xnxx" in u:
        return "xnxx"
    if "xvideos" in u:
        return "xvideos"
    if "pornhub" in u:
        return "pornhub"
    if "spotify.com" in u:
        return "spotify"
    return "unknown"


# ---------------- Generic helper ----------------
async def _get(client: httpx.AsyncClient, url: str, **kw):
    try:
        r = await client.get(url, headers=HEADERS, timeout=TIMEOUT, **kw)
        return r.json() if "json" in r.headers.get("content-type", "") else r.text
    except Exception as e:
        return {"error": str(e)}


# ---------------- Per-platform resolvers ----------------

async def resolve_terabox(client, url):
    # Public working resolver
    endpoints = [
        f"https://api.vreden.web.id/api/terabox?url={url}",
        f"https://terabox.hnn.workers.dev/api/get-info?shorturl={url.split('/')[-1]}&pwd=",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("ok")):
            return {"platform": "terabox", "data": data}
    return {"platform": "terabox", "success": False, "message": "Terabox resolve failed"}


async def resolve_twitter(client, url):
    # Use fxtwitter/vxtwitter — public, no auth, works for X
    api = f"https://api.fxtwitter.com/status/{url.split('/status/')[-1].split('?')[0]}" \
        if "/status/" in url else None
    if not api:
        return {"platform": "twitter", "success": False, "message": "Invalid twitter URL"}
    data = await _get(client, api)
    if isinstance(data, dict) and data.get("code") == 200:
        tweet = data.get("tweet", {})
        media = tweet.get("media", {}) or {}
        videos = []
        for v in media.get("videos", []) or []:
            videos.append({"url": v.get("url"), "quality": "HD", "type": "video"})
        for photo in media.get("photos", []) or []:
            videos.append({"url": photo.get("url"), "type": "image"})
        return {
            "platform": "twitter",
            "success": True,
            "title": tweet.get("text", ""),
            "thumbnail": media.get("videos", [{}])[0].get("thumbnail_url") if media.get("videos") else None,
            "medias": videos,
        }
    return {"platform": "twitter", "success": False, "message": "Twitter resolve failed"}


async def resolve_instagram(client, url):
    # Public vreden resolver (supports Reels, Posts, Stories)
    endpoints = [
        f"https://api.vreden.web.id/api/igdownload?url={url}",
        f"https://api.nexoracle.com/downloader/instagram?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("success") or data.get("result")):
            return {"platform": "instagram", "success": True, "data": data}
    return {"platform": "instagram", "success": False, "message": "Instagram resolve failed"}


async def resolve_facebook(client, url):
    endpoints = [
        f"https://api.vreden.web.id/api/fbdown?url={url}",
        f"https://api.nexoracle.com/downloader/facebook?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("result")):
            return {"platform": "facebook", "success": True, "data": data}
    return {"platform": "facebook", "success": False, "message": "Facebook resolve failed"}


async def resolve_tiktok(client, url):
    endpoints = [
        f"https://api.vreden.web.id/api/tiktok?url={url}",
        f"https://api.nexoracle.com/downloader/tiktok?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("result")):
            return {"platform": "tiktok", "success": True, "data": data}
    return {"platform": "tiktok", "success": False, "message": "TikTok resolve failed"}


async def resolve_youtube(client, url):
    # Works for both long + shorts — uses cobalt-style public API + fallback
    endpoints = [
        f"https://api.vreden.web.id/api/ytmp4?url={url}",
        f"https://api.nexoracle.com/downloader/ytmp4?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("result")):
            return {"platform": "youtube", "success": True, "data": data}
    return {"platform": "youtube", "success": False, "message": "YouTube resolve failed"}


async def resolve_porn(client, url, platform):
    # vreden generic adult resolver; nexoracle also supports
    endpoints = [
        f"https://api.vreden.web.id/api/alldl?url={url}",
        f"https://api.nexoracle.com/downloader/alldl?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("result")):
            return {"platform": platform, "success": True, "data": data}
    return {"platform": platform, "success": False, "message": f"{platform} resolve failed"}


async def resolve_spotify(client, url):
    endpoints = [
        f"https://api.vreden.web.id/api/spotify?url={url}",
        f"https://api.nexoracle.com/downloader/spotify?apikey=free_key@maher_apis&url={url}",
    ]
    for ep in endpoints:
        data = await _get(client, ep)
        if isinstance(data, dict) and (data.get("status") or data.get("result")):
            return {"platform": "spotify", "success": True, "data": data}
    return {"platform": "spotify", "success": False, "message": "Spotify resolve failed"}


# ---------------- Master dispatcher ----------------
async def resolve(url: str):
    platform = detect_platform(url)
    async with httpx.AsyncClient(follow_redirects=True) as client:
        if platform == "terabox":
            return await resolve_terabox(client, url)
        if platform == "twitter":
            return await resolve_twitter(client, url)
        if platform == "instagram":
            return await resolve_instagram(client, url)
        if platform == "facebook":
            return await resolve_facebook(client, url)
        if platform == "tiktok":
            return await resolve_tiktok(client, url)
        if platform == "youtube":
            return await resolve_youtube(client, url)
        if platform in ("xhamster", "xnxx", "xvideos", "pornhub"):
            return await resolve_porn(client, url, platform)
        if platform == "spotify":
            return await resolve_spotify(client, url)
        return {"platform": "unknown", "success": False, "message": "Unsupported URL"}


# ---------------- Routes ----------------
@app.get("/")
def root():
    return {
        "name": "All-in-One Downloader API",
        "version": "1.0.0",
        "endpoint": "/api/download?url=...",
        "supported": [
            "terabox", "twitter/x", "instagram (post/reel/story)",
            "facebook", "tiktok (video/story)", "youtube (long+shorts)",
            "xhamster", "xnxx", "xvideos", "pornhub", "spotify",
        ],
    }


@app.get("/api/download")
async def download(url: str = Query(..., description="Video/Post Page URL")):
    if not url.startswith("http"):
        raise HTTPException(status_code=400, detail="Invalid url")
    try:
        result = await resolve(url)
        return JSONResponse(result)
    except Exception as e:
        return JSONResponse({"success": False, "message": str(e)}, status_code=500)


@app.get("/api/platform")
async def platform(url: str = Query(...)):
    return {"url": url, "platform": detect_platform(url)}


if __name__ == "__main__":
    import uvicorn, os
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))