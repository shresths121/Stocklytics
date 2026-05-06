# =============================================================================
# routes/sector.py  —  Sector Search route  (GET / POST /)
# Thin controller: all heavy logic lives in services/.
# =============================================================================

from __future__ import annotations

import logging

from flask import Blueprint, render_template, request

from app.data.sector_map import SECTOR_MAP, GEO_IMPACT_MAP, resolve_sector
from app.services.news_fetcher import fetch_sector_news
from app.services.sentiment import analyse_articles, aggregate_sentiment
from app.services.event_classifier import classify_articles, dominant_event
from app.services.market_history import build_sector_summary

logger = logging.getLogger(__name__)

sector_bp = Blueprint("sector", __name__)


@sector_bp.route("/", methods=["GET", "POST"])
def index():
    query: str = ""
    results: dict | None = None
    error: str | None = None

    if request.method == "POST":
        query = request.form.get("query", "").strip()
    elif request.method == "GET":
        query = request.args.get("query", "").strip()

    if query:
        sector_key = resolve_sector(query)
        if sector_key is None:
            error = (
                f"No sector found for '{query}'. "
                "Try terms like 'banking', 'IT', 'energy', 'pharma', 'auto', etc."
            )
        else:
            sector_meta = SECTOR_MAP[sector_key]
            ticker = sector_meta["ticker"]
            label = sector_meta["label"]

            # 1. Fetch news
            articles = fetch_sector_news(sector_key, sector_meta, max_articles=12)

            if not articles:
                error = (
                    f"No recent news found for '{label}'. "
                    "Check your FINNHUB_API_KEY or try another sector."
                )
            else:
                # 2. Sentiment analysis
                articles = analyse_articles(articles)
                sentiment_summary = aggregate_sentiment(articles)

                # 3. Event classification
                articles = classify_articles(articles)
                top_event_key = dominant_event(articles)

                # 4. Historical market data
                market_data = build_sector_summary(ticker, label, top_event_key)

                # 5. Geo impact lookup for dominant event
                geo_impact = None
                if top_event_key and top_event_key in GEO_IMPACT_MAP:
                    geo_impact = GEO_IMPACT_MAP[top_event_key]

                results = {
                    "sector_key": sector_key,
                    "sector_label": label,
                    "ticker": ticker,
                    "articles": articles,
                    "sentiment": sentiment_summary,
                    "top_event_key": top_event_key,
                    "geo_impact": geo_impact,
                    "market": market_data,
                }
    elif request.method == "POST":
        error = "Please enter a sector name to search."

    # Available sectors list for the suggestion panel
    sector_list = [
        {"key": k, "label": v["label"]} for k, v in SECTOR_MAP.items()
    ]

    return render_template(
        "index.html",
        query=query,
        results=results,
        error=error,
        sector_list=sector_list,
    )
