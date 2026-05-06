# =============================================================================
# routes/geopolitics.py  —  Geopolitics Dashboard  (GET /geopolitics)
# Fetches macro/political news, classifies events, maps sector impacts.
# =============================================================================

from __future__ import annotations

import logging

from flask import Blueprint, render_template

from app.data.sector_map import SECTOR_MAP, GEO_IMPACT_MAP
from app.services.news_fetcher import fetch_geopolitics_news
from app.services.relevance_filter import filter_geopolitics_articles
from app.services.sentiment import analyse_articles
from app.services.event_classifier import classify_articles

logger = logging.getLogger(__name__)

geo_bp = Blueprint("geopolitics", __name__)


@geo_bp.route("/geopolitics")
def geopolitics():
    # 1. Fetch political/world news via NewsData.io
    # Fetch a wider pool first, then apply relevance filtering.
    raw_articles = fetch_geopolitics_news(max_articles=60)
    target_count = 10
    min_visible_count = 7
    articles: list[dict] = []

    # Adaptive relevance: start strict, then relax automatically until we have enough.
    for threshold in (0.60, 0.54, 0.48):
        candidate = filter_geopolitics_articles(
            raw_articles,
            max_articles=target_count,
            min_relevance=threshold,
        )
        if len(candidate) > len(articles):
            articles = candidate
        if len(articles) >= target_count:
            break

    # Last-resort fallback: never show a blank feed if raw articles exist.
    if raw_articles and not articles:
        articles = filter_geopolitics_articles(
            raw_articles,
            max_articles=target_count,
            min_relevance=0.0,
        )

    # Ensure we show at least 7 items when source data is available.
    if len(articles) < min_visible_count and raw_articles:
        seen_keys = {
            (a.get("url", "").strip(), a.get("title", "").strip().lower())
            for a in articles
        }
        for art in raw_articles:
            key = (art.get("url", "").strip(), art.get("title", "").strip().lower())
            if key in seen_keys:
                continue
            articles.append(art)
            seen_keys.add(key)
            if len(articles) >= min(min_visible_count, target_count):
                break

    error: str | None = None
    if not raw_articles:
        error = (
            "Could not load geopolitical news feed. "
            "Please verify your NEWSDATA_API_KEY."
        )

    # 2. Sentiment
    articles = analyse_articles(articles)

    # 3. Classify macro events
    articles = classify_articles(articles)

    # 4. Build event → sector impact cards
    #    Aggregate which events appear in today's feed
    detected_events: dict[str, int] = {}
    for art in articles:
        evt = art.get("event_type")
        if evt:
            detected_events[evt] = detected_events.get(evt, 0) + 1

    # Build impact cards for detected events (most frequent first)
    impact_cards: list[dict] = []
    for evt_key in sorted(detected_events, key=lambda k: detected_events[k], reverse=True):
        if evt_key not in GEO_IMPACT_MAP:
            continue
        impact = GEO_IMPACT_MAP[evt_key]

        gainers = []
        for sec_key in impact["gainers"]:
            if sec_key in SECTOR_MAP:
                pct = impact["gain_pct"].get(sec_key, 0.0)
                gainers.append({
                    "key": sec_key,
                    "label": SECTOR_MAP[sec_key]["label"],
                    "pct": f"+{pct:.1f}%",
                    "raw_pct": pct,
                })

        losers = []
        for sec_key in impact["losers"]:
            if sec_key in SECTOR_MAP:
                pct = impact["loss_pct"].get(sec_key, 0.0)
                losers.append({
                    "key": sec_key,
                    "label": SECTOR_MAP[sec_key]["label"],
                    "pct": f"{pct:.1f}%",
                    "raw_pct": pct,
                })

        impact_cards.append({
            "event_key": evt_key,
            "event_label": impact["label"],
            "description": impact["description"],
            "gainers": gainers,
            "losers": losers,
            "article_count": detected_events[evt_key],
        })

    # 5. Summary stats
    total = len(articles)
    classified = sum(1 for a in articles if a.get("event_type"))
    positive_count = sum(1 for a in articles if a.get("sentiment_label") == "positive")
    negative_count = sum(1 for a in articles if a.get("sentiment_label") == "negative")

    stats = {
        "raw_articles": len(raw_articles),
        "total_articles": total,
        "classified_articles": classified,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "events_detected": len(detected_events),
    }

    return render_template(
        "geopolitics.html",
        articles=articles,
        impact_cards=impact_cards,
        stats=stats,
        error=error,
    )
