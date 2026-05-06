# =============================================================================
# data/sector_map.py
# Single source of truth for sector → ticker mappings, search keywords,
# and geopolitical event → sector impact tables.
# =============================================================================

# ---------------------------------------------------------------------------
# 1. SECTOR DEFINITIONS
#    key        : canonical sector name (lowercase, used internally)
#    ticker     : NSE/BSE index ticker for yfinance
#    label      : display name shown in UI
#    keywords   : terms used to match a user's free-text search query
# ---------------------------------------------------------------------------
SECTOR_MAP: dict[str, dict] = {
    "banking": {
        "ticker": "^NSEBANK",
        "label": "NIFTY Bank",
        "keywords": ["bank", "banking", "lender", "nbfc", "rbi", "credit",
                     "repo", "monetary", "liquidity", "npa", "loan"],
    },
    "it": {
        "ticker": "^CNXIT",
        "label": "NIFTY IT",
        "keywords": ["it", "tech", "software", "technology", "infosys",
                     "tcs", "wipro", "digital", "saas", "cloud", "ai",
                     "artificial intelligence", "semiconductor"],
    },
    "energy": {
        "ticker": "^CNXENERGY",
        "label": "NIFTY Energy",
        "keywords": ["energy", "oil", "gas", "crude", "petroleum", "fuel",
                     "power", "solar", "wind", "renewable", "opec"],
    },
    "pharma": {
        "ticker": "^CNXPHARMA",
        "label": "NIFTY Pharma",
        "keywords": ["pharma", "pharmaceutical", "drug", "medicine",
                     "healthcare", "biotech", "fda", "clinical", "vaccine",
                     "health"],
    },
    "fmcg": {
        "ticker": "^CNXFMCG",
        "label": "NIFTY FMCG",
        "keywords": ["fmcg", "consumer", "goods", "food", "beverage",
                     "retail", "staples", "household", "consumption",
                     "inflation", "rural"],
    },
    "auto": {
        "ticker": "^CNXAUTO",
        "label": "NIFTY Auto",
        "keywords": ["auto", "automobile", "car", "vehicle", "ev",
                     "electric vehicle", "two wheeler", "suv", "chip",
                     "supply chain", "tata motors", "maruti"],
    },
    "metal": {
        "ticker": "^CNXMETAL",
        "label": "NIFTY Metal",
        "keywords": ["metal", "steel", "iron", "copper", "aluminium",
                     "zinc", "mining", "commodity", "ore", "tata steel",
                     "jsw"],
    },
    "realty": {
        "ticker": "^CNXREALTY",
        "label": "NIFTY Realty",
        "keywords": ["realty", "real estate", "property", "housing",
                     "construction", "reit", "mortgage", "home loan",
                     "infrastructure"],
    },
    "finance": {
        "ticker": "^CNXFINANCE",
        "label": "NIFTY Financial Services",
        "keywords": ["finance", "financial", "insurance", "mutual fund",
                     "asset management", "nbfc", "hdfc", "icici", "bajaj"],
    },
    "media": {
        "ticker": "^CNXMEDIA",
        "label": "NIFTY Media",
        "keywords": ["media", "entertainment", "ott", "streaming",
                     "television", "broadcast", "film", "bollywood",
                     "advertising"],
    },
}

# ---------------------------------------------------------------------------
# 2. GEOPOLITICAL EVENT → SECTOR IMPACT TABLE
#    For each macro event type, define:
#      gainers  : list of sector keys expected to benefit
#      losers   : list of sector keys expected to suffer
#      gain_pct : approximate historical average percentage gain (positive)
#      loss_pct : approximate historical average percentage loss (negative)
# ---------------------------------------------------------------------------
GEO_IMPACT_MAP: dict[str, dict] = {
    "war": {
        "label": "Armed Conflict / War",
        "gainers": ["energy", "metal", "pharma"],
        "losers": ["it", "auto", "realty", "media"],
        "gain_pct": {"energy": 6.2, "metal": 4.1, "pharma": 2.8},
        "loss_pct": {"it": -3.5, "auto": -4.2, "realty": -5.1, "media": -2.9},
        "description": (
            "Armed conflicts historically spike crude oil and commodity "
            "prices (Energy, Metals). Risk-off sentiment hammers rate-sensitive "
            "and discretionary sectors (Realty, Auto, IT)."
        ),
    },
    "inflation": {
        "label": "Inflation / CPI Surge",
        "gainers": ["energy", "metal", "fmcg"],
        "losers": ["banking", "realty", "auto", "it"],
        "gain_pct": {"energy": 3.8, "metal": 3.1, "fmcg": 1.9},
        "loss_pct": {"banking": -2.4, "realty": -3.8, "auto": -2.1, "it": -1.8},
        "description": (
            "High inflation benefits hard-asset sectors (Energy, Metals) and "
            "essential-goods producers (FMCG). Rate-hike expectations punish "
            "credit-sensitive and growth sectors."
        ),
    },
    "rate_hike": {
        "label": "Central Bank Rate Hike",
        "gainers": ["banking", "finance"],
        "losers": ["realty", "auto", "fmcg"],
        "gain_pct": {"banking": 2.1, "finance": 1.7},
        "loss_pct": {"realty": -4.5, "auto": -2.8, "fmcg": -1.5},
        "description": (
            "Rate hikes widen net-interest margins for banks (Banking, Finance). "
            "Borrowing-cost sensitive sectors like Realty and Auto suffer "
            "as EMIs rise and demand slows."
        ),
    },
    "rate_cut": {
        "label": "Central Bank Rate Cut",
        "gainers": ["realty", "auto", "fmcg", "banking"],
        "losers": ["finance"],
        "gain_pct": {"realty": 4.9, "auto": 3.2, "fmcg": 2.1, "banking": 1.8},
        "loss_pct": {"finance": -1.2},
        "description": (
            "Rate cuts compress yields, igniting real-estate demand (Realty) "
            "and consumer credit (Auto, FMCG). Cheaper money re-rates "
            "growth sectors upward."
        ),
    },
    "sanctions": {
        "label": "Economic Sanctions",
        "gainers": ["energy", "pharma"],
        "losers": ["it", "metal", "auto"],
        "gain_pct": {"energy": 5.1, "pharma": 1.8},
        "loss_pct": {"it": -2.9, "metal": -3.4, "auto": -2.5},
        "description": (
            "Sanctions disrupt global supply chains and energy flows. "
            "Domestic-oriented sectors like Pharma hold up; export-driven "
            "sectors (IT) and import-dependent sectors (Auto, Metal) suffer."
        ),
    },
    "trade_war": {
        "label": "Trade War / Tariffs",
        "gainers": ["fmcg", "realty"],
        "losers": ["it", "auto", "metal"],
        "gain_pct": {"fmcg": 2.3, "realty": 1.4},
        "loss_pct": {"it": -3.1, "auto": -3.8, "metal": -4.2},
        "description": (
            "Tariff barriers hurt export-oriented and globally integrated "
            "sectors. Domestic-consumption plays (FMCG, Realty) are relative "
            "safe havens."
        ),
    },
    "pandemic": {
        "label": "Pandemic / Health Crisis",
        "gainers": ["pharma", "it", "fmcg"],
        "losers": ["auto", "realty", "media", "banking"],
        "gain_pct": {"pharma": 12.4, "it": 8.7, "fmcg": 4.1},
        "loss_pct": {"auto": -6.2, "realty": -7.1, "media": -5.4, "banking": -8.3},
        "description": (
            "Health crises rocket Pharma and enable remote-work IT. "
            "Physical-activity sectors (Realty, Auto) and credit books "
            "(Banking) face severe shocks."
        ),
    },
    "election": {
        "label": "Major Election / Political Uncertainty",
        "gainers": ["fmcg", "realty"],
        "losers": ["banking", "it"],
        "gain_pct": {"fmcg": 1.6, "realty": 2.1},
        "loss_pct": {"banking": -1.8, "it": -1.3},
        "description": (
            "Election cycles bring policy uncertainty. Infrastructure and "
            "populist spending (Realty, FMCG) often get pre-election boosts. "
            "Rate-sensitive and reform-dependent sectors pause."
        ),
    },
    "oil_shock": {
        "label": "Oil Price Shock",
        "gainers": ["energy"],
        "losers": ["auto", "fmcg", "banking", "realty"],
        "gain_pct": {"energy": 9.3},
        "loss_pct": {"auto": -3.5, "fmcg": -2.8, "banking": -2.1, "realty": -3.0},
        "description": (
            "An oil shock directly benefits upstream energy companies. "
            "It raises input costs across manufacturing (Auto, FMCG) and "
            "tightens household budgets, hurting broader consumption."
        ),
    },
    "currency_crisis": {
        "label": "Currency / Forex Crisis",
        "gainers": ["it", "pharma"],
        "losers": ["auto", "fmcg", "realty", "banking"],
        "gain_pct": {"it": 5.8, "pharma": 3.2},
        "loss_pct": {"auto": -4.1, "fmcg": -2.5, "realty": -3.2, "banking": -3.7},
        "description": (
            "A weaker rupee is a tailwind for USD-revenue earners (IT, Pharma). "
            "Import-heavy sectors (Auto) and domestic borrowers suffer from "
            "higher import costs and capital flight."
        ),
    },
}

# ---------------------------------------------------------------------------
# 3. HELPER: resolve a free-text sector query → sector key
# ---------------------------------------------------------------------------
def resolve_sector(query: str) -> str | None:
    """
    Given a free-text user query (e.g. 'banking sector' or 'IT stocks'),
    return the best matching internal sector key, or None if no match found.
    """
    q = query.lower().strip()
    # Direct key match first
    if q in SECTOR_MAP:
        return q
    # Keyword scan across all sectors
    for key, meta in SECTOR_MAP.items():
        for kw in meta["keywords"]:
            if kw in q:
                return key
    return None