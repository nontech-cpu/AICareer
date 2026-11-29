import asyncio
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx
from youtube_transcript_api import YouTubeTranscriptApi

from app.core.config import get_settings

logger = logging.getLogger("youtube_adapter")

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_OEMBED_URL = "https://www.youtube.com/oembed"


def _is_valid_video_id(candidate: str) -> bool:
    if len(candidate) != 11:
        return False
    return all(ch.isalnum() or ch in {"-", "_"} for ch in candidate)


def parse_youtube_video_id(url_or_id: str) -> Optional[str]:
    """Extract an 11-character YouTube video ID cleanly using stdlib urllib.parse (no regexes)."""
    raw = (url_or_id or "").strip()
    if not raw:
        return None
    if _is_valid_video_id(raw):
        return raw

    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]

    path_parts = [p for p in parsed.path.split("/") if p]
    if host == "youtu.be" and path_parts:
        vid = path_parts[0]
        return vid if _is_valid_video_id(vid) else None

    if host in {"youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com"}:
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            vid = qs["v"][0]
            return vid if _is_valid_video_id(vid) else None
        if len(path_parts) >= 2 and path_parts[0] in {"embed", "shorts", "live", "v"}:
            vid = path_parts[1]
            return vid if _is_valid_video_id(vid) else None
    return None


def parse_iso8601_duration(iso_dur: str) -> int:
    """Parse ISO-8601 YouTube duration strings like 'PT1H24M10S' into seconds without regexes."""
    if not iso_dur or not iso_dur.startswith("PT"):
        return 0
    body = iso_dur[2:]
    total = 0
    buf = ""
    for ch in body:
        if ch.isdigit():
            buf += ch
        elif ch in {"H", "M", "S"} and buf:
            val = int(buf)
            buf = ""
            if ch == "H":
                total += val * 3600
            elif ch == "M":
                total += val * 60
            else:
                total += val
        else:
            buf = ""
    return total


def extract_chapters_from_description(description: str, max_chapters: int = 20) -> List[str]:
    """Scan video description lines for timestamped chapter headings without regexes."""
    chapters: List[str] = []
    for line in (description or "").splitlines():
        stripped = line.strip()
        if not stripped or ":" not in stripped:
            continue
        first_token = stripped.split()[0].strip("()[]-")
        parts = first_token.split(":")
        if 2 <= len(parts) <= 3 and all(p.isdigit() and 1 <= len(p) <= 2 for p in parts):
            chapters.append(stripped[:140])
            if len(chapters) >= max_chapters:
                break
    return chapters


class YouTubeAdapter:
    async def search_embeddable_lectures(
        self,
        *,
        query: str,
        language_code: str = "en",
        min_duration_seconds: int = 480,
        max_duration_seconds: int = 10800,
        max_results: int = 8,
    ) -> List[Dict[str, Any]]:
        settings = get_settings()
        if not settings.YOUTUBE_API_KEY:
            return []

        lang_hint = (language_code or "en").split("-")[0][:2].lower() or "en"
        async with httpx.AsyncClient(timeout=20) as client:
            search_resp = await client.get(
                f"{YOUTUBE_API_BASE}/search",
                params={
                    "part": "snippet",
                    "q": query,
                    "type": "video",
                    "videoEmbeddable": "true",
                    "safeSearch": "moderate",
                    "relevanceLanguage": lang_hint,
                    "maxResults": max(3, min(max_results, 15)),
                    "key": settings.YOUTUBE_API_KEY,
                },
            )
            search_resp.raise_for_status()
            items = search_resp.json().get("items", [])
            video_ids = [
                it.get("id", {}).get("videoId")
                for it in items
                if it.get("id", {}).get("videoId")
            ]
            if not video_ids:
                return []

            details_resp = await client.get(
                f"{YOUTUBE_API_BASE}/videos",
                params={
                    "part": "snippet,contentDetails,status,statistics",
                    "id": ",".join(video_ids),
                    "key": settings.YOUTUBE_API_KEY,
                },
            )
            details_resp.raise_for_status()
            detailed_items = details_resp.json().get("items", [])

        candidates: List[Dict[str, Any]] = []
        for item in detailed_items:
            status = item.get("status", {})
            if not status.get("embeddable", False) or status.get("privacyStatus") != "public":
                continue
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            stats = item.get("statistics", {})
            duration_sec = parse_iso8601_duration(content.get("duration", ""))
            if duration_sec < min_duration_seconds or duration_sec > max_duration_seconds:
                continue
            description = snippet.get("description", "") or ""
            vid = item.get("id", "")
            candidates.append(
                {
                    "youtube_video_id": vid,
                    "title": snippet.get("title", "Untitled Lecture"),
                    "channel_name": snippet.get("channelTitle", "YouTube Creator"),
                    "description_excerpt": description[:1200],
                    "chapters": extract_chapters_from_description(description),
                    "duration_seconds": duration_sec,
                    "view_count": int(stats.get("viewCount", 0) or 0),
                    "external_url": f"https://www.youtube.com/watch?v={vid}",
                    "default_audio_language": snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage") or "",
                }
            )
        return candidates

    async def fetch_single_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Fetch embeddability and creator attribution via YouTube Data API v3 or official YouTube oEmbed."""
        settings = get_settings()
        if settings.YOUTUBE_API_KEY:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{YOUTUBE_API_BASE}/videos",
                    params={
                        "part": "snippet,contentDetails,status,statistics",
                        "id": video_id,
                        "key": settings.YOUTUBE_API_KEY,
                    },
                )
                resp.raise_for_status()
                items = resp.json().get("items", [])
                if not items:
                    return None
                item = items[0]
                status = item.get("status", {})
                if not status.get("embeddable", False):
                    return None
                snippet = item.get("snippet", {})
                content = item.get("contentDetails", {})
                description = snippet.get("description", "") or ""
                return {
                    "youtube_video_id": video_id,
                    "title": snippet.get("title", "YouTube Lecture"),
                    "channel_name": snippet.get("channelTitle", "YouTube Creator"),
                    "description_excerpt": description[:1200],
                    "chapters": extract_chapters_from_description(description),
                    "duration_seconds": parse_iso8601_duration(content.get("duration", "")),
                    "external_url": f"https://www.youtube.com/watch?v={video_id}",
                }

        # Zero-key official YouTube oEmbed check (also verifies video exists & permits embedding)
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                YOUTUBE_OEMBED_URL,
                params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            )
            if resp.status_code in {401, 403, 404}:
                return None
            resp.raise_for_status()
            data = resp.json()
        return {
            "youtube_video_id": video_id,
            "title": data.get("title", "YouTube Lecture"),
            "channel_name": data.get("author_name", "YouTube Creator"),
            "description_excerpt": "",
            "chapters": [],
            "duration_seconds": 0,
            "external_url": f"https://www.youtube.com/watch?v={video_id}",
        }

    async def fetch_transcript_excerpt(
        self,
        video_id: str,
        language_code: str = "en",
        max_chars: int = 5500,
    ) -> str:
        """Fetch sampled start/middle/late captions so AI can verify full lecture depth without truncation bias."""
        lang_candidates = []
        primary = (language_code or "en").split("-")[0].lower()
        if primary:
            lang_candidates.append(primary)
        if "en" not in lang_candidates:
            lang_candidates.append("en")
        if "hi" not in lang_candidates and primary in {"hi", "hinglish"}:
            lang_candidates.insert(0, "hi")

        def _sync_fetch() -> str:
            api = YouTubeTranscriptApi()
            try:
                transcript = api.fetch(video_id, languages=lang_candidates)
            except Exception:
                try:
                    t_list = api.list(video_id)
                    first_t = next(iter(t_list), None)
                    if not first_t:
                        return ""
                    transcript = first_t.fetch()
                except Exception:
                    return ""

            snippets = list(transcript)
            if not snippets:
                return ""
            n = len(snippets)
            # Sample opening, core middle, and late wrap-up segments evenly so completeness check inspects the whole arc
            if n <= 45:
                chosen = snippets
            else:
                third = n // 3
                chosen = snippets[:18] + snippets[third : third + 18] + snippets[-15:]
            joined = " ".join((getattr(s, "text", "") or "").replace("\n", " ").strip() for s in chosen)
            return joined[:max_chars]

        try:
            return await asyncio.to_thread(_sync_fetch)
        except Exception as exc:
            logger.debug("Transcript unavailable for %s: %s", video_id, exc)
            return ""
