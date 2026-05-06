# =============================================================================
# services/event_classifier.py
# Detects macro-economic event types from news article headlines/summaries.
# CRITICAL: All regex patterns use \b word boundaries to prevent substring
# false-positives (e.g., "Awards" must NOT trigger "war" detection).
# =============================================================================

from __future__ import annotations

import re
import logging
from collections import Counter

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Event pattern definitions
# Each key must match a key in GEO_IMPACT_MAP (sector_map.py).
# Patterns are tried in priority order (first match wins per article).
# ---------------------------------------------------------------------------
_EVENT_PATTERNS: list[tuple[str, list[str]]] = [
    # --- High-confidence, high-priority events first ---
    ("pandemic", [
        r"\bpandemic\b", r"\bcovid\b", r"\bcoronavirus\b", r"\bepidemic\b",
        r"\boutbreak\b", r"\bquarantine\b", r"\blockdown\b", r"\bpathogen\b",
    ]),
    ("oil_shock", [
        r"\boil\s+shock\b", r"\bcrude\s+(?:price|oil)\b", r"\bopec\b",
        r"\bpetroleum\b", r"\benergy\s+crisis\b", r"\bfuel\s+price\b",
        r"\bbrent\b", r"\bwti\b",
    ]),
    ("currency_crisis", [
        r"\bcurrency\s+crisis\b", r"\brupee\s+(?:fall|crash|slump|plunge)\b",
        r"\bforex\b", r"\bexchange\s+rate\b", r"\bdevaluation\b",
        r"\bcapital\s+flight\b", r"\bcurrenc(?:y|ies)\s+(?:weak|depreciat)\w*\b",
    ]),
    ("trade_war", [
        r"\btrade\s+war\b", r"\btariff\b", r"\btrade\s+(?:tension|dispute|barrier)\b",
        r"\bprotectionism\b", r"\bimport\s+duty\b", r"\bcounterv(?:ailing|ail)\b",
        r"\banti-dumping\b",
    ]),
    ("sanctions", [
        r"\bsanction\b", r"\bembargo\b", r"\btrade\s+ban\b",
        r"\bexport\s+(?:ban|restriction|control)\b", r"\bblacklist\b",
    ]),
    # war MUST come after more-specific events to avoid broad matches
    ("war", [
        r"\bwar\b", r"\bmilitary\s+(?:strike|conflict|operation|invasion)\b",
        r"\binvasion\b", r"\bairstr(?:ike|ikes)\b", r"\bbombing\b",
        r"\bgeopolit\w*\b", r"\bterror(?:ism|ist|ists|attack)\b",
        r"\bcoup\b", r"\bceasef(?:ire|ires)\b",
    ]),
    ("rate_hike", [
        r"\brate\s+hike\b", r"\binterest\s+rate\s+(?:rise|raised|hike|increase)\b",
        r"\bhawk(?:ish)?\b", r"\btightening\s+(?:cycle|policy|monetary)\b",
        r"\bfed\s+hike\b", r"\brbi\s+(?:hike|raise)\b",
    ]),
    ("rate_cut", [
        r"\brate\s+cut\b", r"\binterest\s+rate\s+(?:cut|reduce|lower|slash)\b",
        r"\bdov(?:ish)?\b", r"\beasing\s+(?:cycle|policy|monetary)\b",
        r"\bfed\s+(?:cut|pivot|lower)\b", r"\brbi\s+(?:cut|easing|lower)\b",
    ]),
    ("inflation", [
        r"\binflation\b", r"\bcpi\b", r"\bwpi\b", r"\bprice\s+(?:rise|surge|spike)\b",
        r"\bcost\s+of\s+living\b", r"\bstagflation\b", r"\bcore\s+inflation\b",
        r"\bhyperinflation\b",
    ]),
    ("election", [
        r"\belection\b", r"\bpolling\b", r"\bvote\b", r"\bballot\b",
        r"\bmandate\b", r"\bgovernment\s+formation\b", r"\bpolitical\s+(?:uncertainty|risk|crisis)\b",
        r"\bcoalition\b", r"\bprime\s+minister\s+(?:elect|win|win)\b",
    ]),
]

# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

def classify_event(text: str) -> str | None:
    """
    Given a headline or body text, return the event type key (e.g. 'war')
    or None if no macro event is detected.

    Uses \b word boundaries on ALL patterns — no substring accidents.
    """
    text_lower = text.lower()
    for event_key, patterns in _EVENT_PATTERNS:
        for pattern in patterns:
            if re.search(pattern, text_lower):
                return event_key
    return None


def classify_articles(articles: list[dict]) -> list[dict]:
    """
    Attach 'event_type' to each article dict (in-place + return).
    event_type is the key from GEO_IMPACT_MAP, or None for general updates.
    Also attaches 'event_label' — human readable string, or '-' for None.
    """
    from app.data.sector_map import GEO_IMPACT_MAP  # local import to avoid circularity

    for art in articles:
        text = art.get("title", "") + " " + art.get("summary", "")
        event_key = classify_event(text)
        art["event_type"] = event_key
        if event_key and event_key in GEO_IMPACT_MAP:
            art["event_label"] = GEO_IMPACT_MAP[event_key]["label"]
            art["event_description"] = GEO_IMPACT_MAP[event_key]["description"]
        else:
            art["event_label"] = "General Update"
            art["event_description"] = "-"
    return articles


def dominant_event(articles: list[dict]) -> str | None:
    """
    From a batch of classified articles, return the single most frequently
    detected event type (ignoring None / general updates).
    Returns None if no macro event dominates.
    """
    counter: Counter[str] = Counter()
    for art in articles:
        evt = art.get("event_type")
        if evt:
            counter[evt] += 1
    if not counter:
        return None
    top_event, top_count = counter.most_common(1)[0]
    # Require at least 2 articles to confirm an event as dominant
    return top_event if top_count >= 2 else None