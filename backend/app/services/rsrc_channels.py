"""Integrated Research-Sources (rsrc) Public Channel Extractors for SOFA INTEL DZ.
Provides dependency-free HTML/OpenGraph parsing, YouTube oEmbed, X/FxTwitter public reading,
and structured envelope output with SSRF & Prompt-Injection protection.
Copyright (c) 2026 saifiwalid. (Includes MIT-licensed patterns from SamuelZ12/research-sources).
"""

from html.parser import HTMLParser
import re
from urllib.parse import quote, urlsplit

import httpx

from app.agents.social_harvester import detect_social_platform, extract_social_listing_metadata
from app.security import neutralize_untrusted_content, validate_external_url

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept-Language": "ar,fr;q=0.9,en;q=0.8",
}

SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template"})


class OpenGraphPageParser(HTMLParser):
    """Dependency-free HTML parser inspired by rsrc/channels/instagram.py & html_markdown.py."""

    def __init__(self):
        super().__init__()
        self.og: dict[str, str] = {}
        self.title: str = ""
        self._in_title = False
        self._skip_depth = 0
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in SKIP_TAGS:
            self._skip_depth += 1
            return
        if t == "title":
            self._in_title = True
        elif t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            prop = attr_map.get("property") or attr_map.get("name") or ""
            content = attr_map.get("content", "")
            if prop.lower().startswith(("og:", "twitter:", "description")) and content:
                self.og[prop.lower()] = content

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title += data
        cleaned = data.strip()
        if cleaned:
            self._text_parts.append(cleaned)

    def extracted_text(self, max_chars: int = 5000) -> str:
        joined = " ".join(self._text_parts)
        return re.sub(r"\s+", " ", joined).strip()[:max_chars]


def read_youtube_public(url: str) -> dict:
    """Read public YouTube video metadata via official oEmbed (no API key or login required)."""
    safe_url = validate_external_url(url)
    oembed_url = f"https://www.youtube.com/oembed?url={quote(safe_url, safe='')}&format=json"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            r = client.get(oembed_url)
            if r.status_code != 200:
                return {"ok": False, "channel": "youtube", "action": "read", "error": {"code": "NOT_FOUND", "message": f"HTTP {r.status_code}"}}
            data = r.json()
            title = neutralize_untrusted_content(data.get("title", ""))
            author = neutralize_untrusted_content(data.get("author_name", ""))
            specs = extract_social_listing_metadata(f"{title} {author}", safe_url)
            return {
                "ok": True,
                "channel": "youtube",
                "action": "read",
                "backend": "youtube_oembed",
                "url": safe_url,
                "title": title,
                "author": author,
                "thumbnail_url": data.get("thumbnail_url"),
                "extracted": specs,
                "error": None,
            }
    except Exception as exc:
        return {"ok": False, "channel": "youtube", "action": "read", "error": {"code": "UPSTREAM_BROKEN", "message": str(exc)[:140]}}


def read_x_public(url: str) -> dict:
    """Read a public X/Twitter post via FxTwitter public API (no login required)."""
    safe_url = validate_external_url(url)
    m = re.search(r"(?:x\.com|twitter\.com)/([^/]+)/status/(\d+)", safe_url, re.I)
    if not m:
        return {"ok": False, "channel": "x", "action": "read", "error": {"code": "BAD_INPUT", "message": "Not a valid X status URL"}}
    api_url = f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}"
    try:
        with httpx.Client(timeout=10.0, headers=HEADERS) as client:
            r = client.get(api_url)
            if r.status_code != 200:
                return {"ok": False, "channel": "x", "action": "read", "error": {"code": "NOT_FOUND", "message": f"HTTP {r.status_code}"}}
            tweet = r.json().get("tweet", {})
            text = neutralize_untrusted_content(tweet.get("text", ""))
            specs = extract_social_listing_metadata(text, safe_url)
            return {
                "ok": True,
                "channel": "x",
                "action": "read",
                "backend": "fxtwitter_public",
                "url": safe_url,
                "title": neutralize_untrusted_content(tweet.get("author", {}).get("name", "")),
                "extracted": specs,
                "error": None,
            }
    except Exception as exc:
        return {"ok": False, "channel": "x", "action": "read", "error": {"code": "UPSTREAM_BROKEN", "message": str(exc)[:140]}}


def read_opengraph_public(url: str) -> dict:
    """Extract OpenGraph metadata & clean text from any public URL (Instagram, Ouedkniss, Storefronts)."""
    safe_url = validate_external_url(url)
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True, headers=HEADERS) as client:
            r = client.get(safe_url)
            if r.status_code != 200:
                return {"ok": False, "channel": detect_social_platform(safe_url), "action": "read", "error": {"code": "UPSTREAM_BROKEN", "message": f"HTTP {r.status_code}"}}
            parser = OpenGraphPageParser()
            parser.feed(r.text)
            og_title = neutralize_untrusted_content(parser.og.get("og:title") or parser.title)
            og_desc = neutralize_untrusted_content(parser.og.get("og:description") or parser.og.get("description") or "")
            body_text = neutralize_untrusted_content(parser.extracted_text())
            combined = f"{og_title} {og_desc} {body_text}".strip()
            specs = extract_social_listing_metadata(combined, safe_url)
            return {
                "ok": True,
                "channel": detect_social_platform(safe_url),
                "action": "read",
                "backend": "rsrc_opengraph",
                "url": safe_url,
                "title": og_title,
                "description": og_desc,
                "image": parser.og.get("og:image"),
                "extracted": specs,
                "error": None,
            }
    except Exception as exc:
        return {"ok": False, "channel": detect_social_platform(safe_url), "action": "read", "error": {"code": "TIMEOUT", "message": str(exc)[:140]}}


def read_any_public_source(url: str) -> dict:
    """Route a public URL to the best rsrc channel extractor."""
    safe_url = validate_external_url(url)
    host = (urlsplit(safe_url).hostname or "").lower()
    if "youtube.com" in host or "youtu.be" in host:
        return read_youtube_public(safe_url)
    if "x.com" in host or "twitter.com" in host:
        return read_x_public(safe_url)
    return read_opengraph_public(safe_url)
