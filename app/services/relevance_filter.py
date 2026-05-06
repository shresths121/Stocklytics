# =============================================================================
# services/relevance_filter.py
# Filters geopolitical feed items using:
#   1) rule-based keyword scoring
#   2) optional NLP zero-shot relevance model (fallback-safe)
# =============================================================================

from __future__ import annotations

import logging
import re
from functools import lru_cache

logger = logging.getLogger(__name__)

# Terms that indicate macro/geopolitical relevance.
_GEO_TERMS: tuple[str, ...] = (
    "geopolitical", "geopolitics", "war", "conflict", "invasion", "military",
    "strike", "sanction", "embargo", "tariff", "trade war", "trade dispute",
    "inflation", "cpi", "wpi", "interest rate", "rate hike", "rate cut",
    "central bank", "federal reserve", "fed", "rbi", "ecb", "boe",
    "election", "parliament", "government", "policy", "budget",
    "currency", "forex", "devaluation", "oil", "crude", "opec", "energy crisis",
    "nato", "border", "diplomatic", "ceasefire", "terror", "global risk",
)

# Terms that usually indicate company-specific or promotional news.
_IRRELEVANT_TERMS: tuple[str, ...] = (
    "quarter results", "fiscal", "earnings", "revenue", "net income", "eps",
    "guidance", "dividend", "shareholder", "investor conference", "webinar",
    "product launch", "partnership", "merger", "acquisition", "hiring",
    "brand campaign", "award", "sustainability report", "customer win",
)

_LOW_SIGNAL_SOURCES: frozenset[str] = frozenset({
    "cision",
    "prnewswire",
    "businesswire",
    "globenewswire",
})

_HARD_EXCLUDE_RE = re.compile(
    r"\b(?:q[1-4]|quarter|fiscal)\b.*\b(?:results|earnings|revenue)\b",
    flags=re.IGNORECASE,
)


def _keyword_score(text: str) -> float:
    blob = text.lower()
    geo_hits = sum(1 for t in _GEO_TERMS if t in blob)
    bad_hits = sum(1 for t in _IRRELEVANT_TERMS if t in blob)

    if geo_hits == 0 and bad_hits == 0:
        return 0.45

    raw = 0.50 + 0.10 * geo_hits - 0.08 * bad_hits
    return max(0.0, min(1.0, raw))


@lru_cache(maxsize=1)
def _load_relevance_model():
    """
    Optional zero-shot classifier. Falls back cleanly if unavailable.
    """
    try:
        from transformers import pipeline  # type: ignore

        logger.info("Loading relevance zero-shot model (facebook/bart-large-mnli)...")
        clf = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
        logger.info("Relevance zero-shot model loaded.")
        return clf
    except Exception as exc:  # noqa: BLE001
        logger.warning("Relevance model unavailable (%s). Using rule-based filtering only.", exc)
        return None


def _nlp_relevance_score(text: str) -> float | None:
    clf = _load_relevance_model()
    if clf is None:
        return None

    try:
        result = clf(
            text[:700],
            candidate_labels=[
                "geopolitical or macroeconomic event with market impact",
                "company-specific or promotional business update",
            ],
            multi_label=False,
        )
        labels = result.get("labels", [])
        scores = result.get("scores", [])
        if not labels or not scores:
            return None

        top_label = labels[0].lower()
        top_score = float(scores[0])

        if "geopolitical or macroeconomic event" in top_label:
            return max(0.0, min(1.0, top_score))
        return max(0.0, min(1.0, 1.0 - top_score))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Relevance model inference failed (%s).", exc)
        return None


def filter_geopolitics_articles(
    articles: list[dict],
    max_articles: int = 20,
    min_relevance: float = 0.58,
) -> list[dict]:
    """
    Return filtered/sorted geopolitical articles with an attached relevance score.
    """
    from app.services.event_classifier import classify_event  # local import

    scored: list[tuple[int, float, dict]] = []
    for idx, art in enumerate(articles):
        title = art.get("title", "")
        summary = art.get("summary", "")
        source = (art.get("source", "") or "").lower()
        text = f"{title} {summary}".strip()
        if not text:
            continue

        rule_score = _keyword_score(text)
        nlp_score = _nlp_relevance_score(text)
        event_hint = classify_event(text)

        combined = rule_score if nlp_score is None else (0.55 * rule_score + 0.45 * nlp_score)

        if event_hint:
            combined += 0.12
        if source in _LOW_SIGNAL_SOURCES:
            combined -= 0.08
        if _HARD_EXCLUDE_RE.search(text) and not event_hint:
            combined -= 0.20

        combined = max(0.0, min(1.0, combined))

        # Keep if it passes threshold, or classifier detects a known macro event.
        if combined >= min_relevance or event_hint:
            art["relevance_score"] = round(combined, 3)
            art["relevance_label"] = "high" if combined >= 0.72 else "medium"
            scored.append((idx, combined, art))

    # High relevance first, preserve original order as tiebreaker.
    scored.sort(key=lambda x: (-x[1], x[0]))
    return [item[2] for item in scored[:max_articles]]
