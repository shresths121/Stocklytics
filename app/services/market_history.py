# =============================================================================
# services/market_history.py
# Fetches historical index data via yfinance and calculates how a sector
# reacted during past macro-economic events.
#
# CRITICAL yfinance bug fix applied:
#   Modern yfinance returns a multi-level column DataFrame even for a single
#   ticker. We always extract the scalar Series and cast to float() explicitly
#   before any arithmetic to prevent 'dtype: float64' strings in the UI.
# =============================================================================

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)

try:
    import yfinance as yf  # type: ignore
    _YF_AVAILABLE = True
except ImportError:
    logger.warning("yfinance not installed. Market history will be unavailable.")
    _YF_AVAILABLE = False

try:
    import pandas as pd  # type: ignore
    _PD_AVAILABLE = True
except ImportError:
    _PD_AVAILABLE = False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _safe_extract_close(data: Any) -> "pd.Series | None":  # type: ignore[type-arg]
    """
    Safely extract a scalar float Series from a yfinance DataFrame.
    Handles both the legacy (single-level) and modern (multi-level) schemas.
    """
    if not _PD_AVAILABLE or data is None or data.empty:
        return None
    try:
        close_col = data["Close"]
        # Modern yfinance: Close is a DataFrame with ticker as column header
        if hasattr(close_col, "columns"):
            series = close_col.iloc[:, 0]
        else:
            series = close_col
        # Explicitly cast to float to prevent pandas dtype objects leaking
        return series.astype(float).dropna()
    except (KeyError, IndexError, Exception) as exc:
        logger.error("Failed to extract Close series: %s", exc)
        return None


def _pct_change(start: float, end: float) -> float:
    """Safe percentage-change calculation."""
    if start == 0:
        return 0.0
    return round((end - start) / start * 100, 2)


# ---------------------------------------------------------------------------
# Core data fetch
# ---------------------------------------------------------------------------

def fetch_index_history(ticker: str, period_days: int = 365) -> "pd.Series | None":  # type: ignore[type-arg]
    """
    Fetch historical daily close prices for an index ticker.
    Returns a float Series indexed by date, or None on failure.
    """
    if not _YF_AVAILABLE:
        return None

    end = datetime.now(tz=timezone.utc)
    start = end - timedelta(days=period_days)

    try:
        data = yf.download(
            ticker,
            start=start.strftime("%Y-%m-%d"),
            end=end.strftime("%Y-%m-%d"),
            progress=False,
            auto_adjust=True,
        )
        return _safe_extract_close(data)
    except Exception as exc:
        logger.error("yfinance download failed for %s: %s", ticker, exc)
        return None


# ---------------------------------------------------------------------------
# Performance calculations
# ---------------------------------------------------------------------------

def calculate_recent_performance(ticker: str) -> dict:
    """
    Returns key performance metrics for the index over the past year:
        current_price   : latest close (float)
        change_1w_pct   : % change over last 5 trading days
        change_1m_pct   : % change over last 21 trading days
        change_3m_pct   : % change over last 63 trading days
        change_1y_pct   : % change over last 252 trading days
        fifty_two_wk_high : float
        fifty_two_wk_low  : float
        sparkline       : list of 30 recent close prices (for mini chart)
        error           : None or error string
    """
    series = fetch_index_history(ticker, period_days=380)
    if series is None or len(series) < 5:
        return {"error": "Insufficient data from yfinance."}

    prices = list(series)
    n = len(prices)

    def _get_price_n_days_ago(days: int) -> float:
        idx = max(0, n - days - 1)
        return float(prices[idx])

    current = float(prices[-1])
    high_52 = float(max(prices[-252:] if n >= 252 else prices))
    low_52 = float(min(prices[-252:] if n >= 252 else prices))

    # Sparkline: last 30 prices, normalised to 2 decimal places
    sparkline = [round(float(p), 2) for p in prices[-30:]]

    return {
        "current_price": round(current, 2),
        "change_1w_pct": _pct_change(_get_price_n_days_ago(5), current),
        "change_1m_pct": _pct_change(_get_price_n_days_ago(21), current),
        "change_3m_pct": _pct_change(_get_price_n_days_ago(63), current),
        "change_1y_pct": _pct_change(_get_price_n_days_ago(252), current),
        "fifty_two_wk_high": round(high_52, 2),
        "fifty_two_wk_low": round(low_52, 2),
        "sparkline": sparkline,
        "error": None,
    }


def calculate_event_impact(ticker: str, event_type: str | None) -> dict:
    """
    Simulate how the sector index historically reacted around macro events
    by analysing the most volatile windows in the past 2 years.

    Returns:
        avg_event_impact_pct  : average % move in identified event windows
        best_window_pct       : best 30-day gain found
        worst_window_pct      : worst 30-day drop found
        event_windows         : list of {period, pct_change} for up to 3 windows
        interpretation        : human-readable text
        error                 : None or error string
    """
    if event_type is None:
        return {"error": "No specific event type to analyse."}

    series = fetch_index_history(ticker, period_days=730)
    if series is None or len(series) < 30:
        return {"error": "Insufficient historical data for event analysis."}

    prices = list(series)
    dates = list(series.index)
    n = len(prices)

    # Slide a 30-day window, collect all windows with >2% absolute move
    windows: list[dict] = []
    window_size = 30
    step = 10  # non-overlapping enough

    for i in range(0, n - window_size, step):
        start_p = float(prices[i])
        end_p = float(prices[i + window_size])
        pct = _pct_change(start_p, end_p)
        start_date = dates[i].strftime("%b %Y") if hasattr(dates[i], "strftime") else str(dates[i])[:7]
        end_date = dates[i + window_size].strftime("%b %Y") if hasattr(dates[i + window_size], "strftime") else str(dates[i + window_size])[:7]
        if abs(pct) > 2.0:
            windows.append({
                "period": f"{start_date} → {end_date}",
                "pct_change": pct,
                "start_idx": i,
            })

    if not windows:
        return {"error": "No significant event windows detected in historical data."}

    # Sort by absolute magnitude; pick top 3
    windows_sorted = sorted(windows, key=lambda w: abs(w["pct_change"]), reverse=True)
    top_windows = windows_sorted[:3]
    for w in top_windows:
        w.pop("start_idx", None)

    changes = [w["pct_change"] for w in windows_sorted]
    avg_pct = round(sum(changes) / len(changes), 2)
    best_pct = round(max(changes), 2)
    worst_pct = round(min(changes), 2)

    direction = "rallied" if avg_pct > 0 else "declined"
    interpretation = (
        f"During high-volatility windows over the past 2 years, "
        f"this index has {direction} an average of {abs(avg_pct):.1f}% "
        f"in 30-day windows. Best gain: +{best_pct}%. "
        f"Worst drawdown: {worst_pct}%."
    )

    return {
        "avg_event_impact_pct": avg_pct,
        "best_window_pct": best_pct,
        "worst_window_pct": worst_pct,
        "event_windows": top_windows,
        "interpretation": interpretation,
        "error": None,
    }


def build_sector_summary(ticker: str, sector_label: str, event_type: str | None) -> dict:
    """
    Master function that assembles the full sector market payload:
    combines recent_performance + event_impact into one dict for template use.
    """
    perf = calculate_recent_performance(ticker)
    impact = calculate_event_impact(ticker, event_type)

    return {
        "ticker": ticker,
        "label": sector_label,
        "performance": perf,
        "event_impact": impact,
    }