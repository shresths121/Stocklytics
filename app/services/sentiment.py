# =============================================================================
# services/sentiment.py
# AI sentiment analysis using ProsusAI/finbert (Hugging Face).
#   - Model is loaded ONCE via @lru_cache → zero repeated downloads.
#   - Lightweight keyword fallback activates automatically if transformers
#     is unavailable or the model fails to download.
#   - Public surface: analyse_articles(articles) → enriched list with
#     sentiment label + score attached to each article dict.
# =============================================================================

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Literal

logger = logging.getLogger(__name__)

SentimentLabel = Literal["positive", "negative", "neutral"]

# ---------------------------------------------------------------------------
# Keyword fallback tables
# ---------------------------------------------------------------------------
_POSITIVE_KWS = frozenset({
    "surge", "soar", "rally", "gain", "rise", "jump", "boost", "strong",
    "growth", "profit", "record", "beat", "high", "up", "bull", "recovery",
    "outperform", "expand", "exceed", "upgrade", "opportunity", "robust",
})
_NEGATIVE_KWS = frozenset({
    "fall", "drop", "crash", "decline", "loss", "weak", "risk", "fear",
    "sell", "bear", "plunge", "cut", "miss", "low", "down", "recession",
    "crisis", "sanction", "default", "downgrade", "volatile", "pressure",
    "concern", "slowdown", "contract", "shrink", "disappoint",
})


def _keyword_sentiment(text: str) -> tuple[SentimentLabel, float]:
    """Rule-based fallback sentiment — O(n) over keyword sets."""
    words = set(re.sub(r"[^\w\s]", "", text.lower()).split())
    pos = len(words & _POSITIVE_KWS)
    neg = len(words & _NEGATIVE_KWS)
    if pos == neg == 0:
        return "neutral", 0.50
    total = pos + neg
    if pos > neg:
        return "positive", round(0.50 + 0.50 * pos / total, 4)
    return "negative", round(0.50 + 0.50 * neg / total, 4)


# ---------------------------------------------------------------------------
# FinBERT loader — cached at the application level
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _load_finbert():
    """
    Load the FinBERT pipeline exactly once per process lifetime.
    Returns the pipeline object, or None if loading fails.
    """
    try:
        from transformers import pipeline  # type: ignore
        logger.info("Loading ProsusAI/finbert … (first call only)")
        clf = pipeline(
            "text-classification",
            model="ProsusAI/finbert",
            tokenizer="ProsusAI/finbert",
            top_k=1,
        )
        logger.info("FinBERT loaded successfully.")
        return clf
    except Exception as exc:  # noqa: BLE001
        logger.warning("FinBERT unavailable (%s). Keyword fallback active.", exc)
        return None


# ---------------------------------------------------------------------------
# Label normaliser (FinBERT returns 'positive'/'negative'/'neutral')
# ---------------------------------------------------------------------------

def _normalise_label(raw: str) -> SentimentLabel:
    r = raw.lower().strip()
    if r in ("positive",):
        return "positive"
    if r in ("negative",):
        return "negative"
    return "neutral"


# ---------------------------------------------------------------------------
# Core inference
# ---------------------------------------------------------------------------

def _run_sentiment(text: str) -> tuple[SentimentLabel, float]:
    """
    Run sentiment on a single text string.
    Tries FinBERT first; falls back to keyword heuristic.
    Truncates input to 512 chars to stay within BERT token limits.
    """
    text = text.strip()[:512]
    if not text:
        return "neutral", 0.50

    clf = _load_finbert()
    if clf is None:
        return _keyword_sentiment(text)

    try:
        result = clf(text)
        # pipeline returns [[{label, score}]] with top_k=1
        if result and result[0]:
            item = result[0][0] if isinstance(result[0], list) else result[0]
            return _normalise_label(item["label"]), round(float(item["score"]), 4)
    except Exception as exc:  # noqa: BLE001
        logger.warning("FinBERT inference failed (%s); using fallback.", exc)

    return _keyword_sentiment(text)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyse_articles(articles: list[dict]) -> list[dict]:
    """
    Attach sentiment to each article dict (in-place + return).
    Each article gains:
        sentiment_label : 'positive' | 'negative' | 'neutral'
        sentiment_score : float 0–1
        sentiment_pct   : str e.g. '87.4%'
    The text fed to the model = title + ' ' + summary (first 300 chars).
    """
    for art in articles:
        combined = art.get("title", "") + " " + art.get("summary", "")[:300]
        label, score = _run_sentiment(combined)
        art["sentiment_label"] = label
        art["sentiment_score"] = score
        art["sentiment_pct"] = f"{score * 100:.1f}%"
    return articles


def aggregate_sentiment(articles: list[dict]) -> dict:
    """
    Given a list of articles already processed by analyse_articles(),
    return an aggregated sentiment summary:
        overall_label : dominant label
        avg_score     : average score
        counts        : {positive: n, negative: n, neutral: n}
        mood_pct      : percentage of positive articles (for progress bars)
    """
    counts: dict[SentimentLabel, int] = {"positive": 0, "negative": 0, "neutral": 0}
    scores: list[float] = []

    for art in articles:
        lbl = art.get("sentiment_label", "neutral")
        counts[lbl] = counts.get(lbl, 0) + 1  # type: ignore[arg-type]
        scores.append(float(art.get("sentiment_score", 0.5)))

    if not scores:
        return {
            "overall_label": "neutral",
            "avg_score": 0.50,
            "counts": counts,
            "mood_pct": 50,
        }

    avg = sum(scores) / len(scores)
    dominant = max(counts, key=lambda k: counts[k])

    # mood_pct: 0–100 scale (50 = neutral baseline)
    pos_frac = counts["positive"] / len(scores)
    neg_frac = counts["negative"] / len(scores)
    mood_pct = int(50 + 50 * (pos_frac - neg_frac))

    return {
        "overall_label": dominant,
        "avg_score": round(avg, 4),
        "counts": counts,
        "mood_pct": mood_pct,
    }