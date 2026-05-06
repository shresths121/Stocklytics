# =============================================================================
# services/news_fetcher.py
# Handles all external news API calls:
#   - Finnhub  → sector search (/), category: general + sector keywords
#   - NewsData.io → geopolitics (/geopolitics), category: politics, world
# Includes smart deduplication (≥5 shared meaningful tokens = duplicate).
# =============================================================================

from __future__ import annotations

import os
import re
import string
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Stopwords to ignore during deduplication token comparison
# ---------------------------------------------------------------------------
_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
    "been", "has", "have", "had", "it", "its", "this", "that", "these",
    "those", "will", "would", "could", "should", "may", "might", "can",
    "do", "does", "did", "not", "no", "new", "says", "said", "says",
    "over", "after", "up", "out", "about", "into", "than", "more", "also",
})

_DEDUP_THRESHOLD = 5  # shared meaningful tokens → duplicate


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _meaningful_tokens(text: str) -> set[str]:
    """Strip punctuation, lowercase, remove stopwords."""
    text = text.lower().translate(str.maketrans("", "", string.punctuation))
    return {w for w in text.split() if w not in _STOPWORDS and len(w) > 2}


def _deduplicate(articles: list[dict]) -> list[dict]:
    """
    Remove near-duplicate articles using the 5-token overlap rule.
    Keeps the first occurrence encountered.
    """
    seen_token_sets: list[set[str]] = []
    unique: list[dict] = []
    for article in articles:
        tokens = _meaningful_tokens(article.get("title", ""))
        is_dup = any(
            len(tokens & seen) >= _DEDUP_THRESHOLD for seen in seen_token_sets
        )
        if not is_dup:
            seen_token_sets.append(tokens)
            unique.append(article)
    return unique


def _parse_finnhub_ts(ts: int | None) -> str:
    """Convert a Unix timestamp to a readable date string."""
    if not ts:
        return "Unknown date"
    try:
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        return dt.strftime("%d %b %Y, %H:%M UTC")
    except Exception:
        return "Unknown date"


# ---------------------------------------------------------------------------
# PUBLIC API
# ---------------------------------------------------------------------------

def fetch_sector_news(sector_key: str, sector_meta: dict, max_articles: int = 12) -> list[dict]:
    """
    Fetch sector-specific financial news from Finnhub.
    Uses 'category=general' + filters by sector keyword in headlines.
    Falls back to broader search if too few results are returned.

    Returns a list of normalised article dicts:
        {title, summary, url, source, published_at}
    """
    api_key = os.getenv("FINNHUB_API_KEY", "")
    if not api_key:
        logger.warning("FINNHUB_API_KEY not set; returning empty news list.")
        return []

    # Build date window: last 7 days
    now = datetime.now(tz=timezone.utc)
    from_date = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    to_date = now.strftime("%Y-%m-%d")

    base_url = "https://finnhub.io/api/v1/news"
    params: dict[str, Any] = {
        "category": "general",
        "token": api_key,
    }

    raw_articles: list[dict] = []
    try:
        resp = requests.get(base_url, params=params, timeout=10)
        resp.raise_for_status()
        raw_articles = resp.json() or []
    except requests.RequestException as exc:
        logger.error("Finnhub request failed: %s", exc)
        return []

    # Filter by sector keywords (case-insensitive, substring OK in title/summary)
    keywords = sector_meta.get("keywords", [sector_key])
    filtered: list[dict] = []
    for art in raw_articles:
        text_blob = (art.get("headline", "") + " " + art.get("summary", "")).lower()
        if any(kw.lower() in text_blob for kw in keywords):
            filtered.append(art)

    # Normalise schema
    normalised: list[dict] = []
    for art in filtered:
        normalised.append({
            "title": art.get("headline", "No title"),
            "summary": art.get("summary", ""),
            "url": art.get("url", "#"),
            "source": art.get("source", "Finnhub"),
            "published_at": _parse_finnhub_ts(art.get("datetime")),
        })

    # Deduplicate then cap
    deduped = _deduplicate(normalised)
    return deduped[:max_articles]


def fetch_geopolitics_news(max_articles: int = 20) -> list[dict]:
    """
    Fetch macro/geopolitical news from NewsData.io.
    Uses minimal parameters for compatibility with free tier API.

    Returns a list of normalised article dicts:
        {title, summary, url, source, published_at, country}
    """
    api_key = os.getenv("NEWSDATA_API_KEY", "")
    if not api_key:
        logger.warning("NEWSDATA_API_KEY not set; returning empty geopolitics feed.")
        return []

    base_url = "https://newsdata.io/api/1/news"
    
    # Try minimal parameters first - NewsData.io free tier may have restrictions
    params: dict[str, Any] = {
        "apikey": api_key,
        "language": "en",
    }

    raw_results: list[dict] = []
    try:
        resp = requests.get(base_url, params=params, timeout=12)
        resp.raise_for_status()
        data = resp.json()
        raw_results = data.get("results", [])
        logger.info("NewsData.io returned %d articles", len(raw_results))
    except requests.RequestException as exc:
        logger.error("NewsData.io request failed: %s (status may indicate API tier limitation)", exc)
        return []
    except ValueError as exc:
        logger.error("NewsData.io JSON parse error: %s", exc)
        return []

    # Normalise schema
    normalised: list[dict] = []
    for art in raw_results:
        title = art.get("title") or "No title"
        description = art.get("description") or art.get("content") or ""
        # Trim long descriptions to 300 chars for UI
        if len(description) > 300:
            description = description[:297] + "…"

        # Parse published date
        pub_raw = art.get("pubDate", "")
        try:
            pub_dt = datetime.strptime(pub_raw, "%Y-%m-%d %H:%M:%S")
            published_at = pub_dt.strftime("%d %b %Y, %H:%M UTC")
        except ValueError:
            published_at = pub_raw or "Unknown date"

        # Country tags
        countries = art.get("country") or []
        country_str = ", ".join(c.upper() for c in countries[:3]) if countries else "Global"

        normalised.append({
            "title": title,
            "summary": description,
            "url": art.get("link", "#"),
            "source": art.get("source_id", "NewsData"),
            "published_at": published_at,
            "country": country_str,
        })

    deduped = _deduplicate(normalised)
    return deduped[:max_articles]