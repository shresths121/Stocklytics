# Stocklytics

Stocklytics is a Flask-based market intelligence dashboard with two major workflows:
- Sector intelligence (`/`): sector-level news sentiment, macro event detection, and historical index performance.
- Geopolitics intelligence (`/geopolitics`): filtered macro/geopolitical news feed with event-to-sector impact mapping.

## Core Features

- Sector search with query normalization against an internal sector map.
- News ingestion from Finnhub (sector flow) and NewsData.io (geopolitics flow).
- Sentiment scoring via FinBERT (`ProsusAI/finbert`) with automatic keyword fallback.
- Macro event classification (war, inflation, rate hike/cut, sanctions, election, etc.).
- Geopolitics relevance filtering using:
- Rule-based relevance scoring
- Optional NLP zero-shot relevance scoring
- Adaptive thresholds to avoid empty feeds
- Event impact cards that map detected macro events to likely sector gainers/losers.

## Tech Stack

- Python 3.10+
- Flask
- Requests
- yfinance + pandas + numpy
- transformers + torch (for NLP models)

## Project Structure

```text
Stocklytics/
  app/
    __init__.py                 # Flask app factory
    data/
      sector_map.py             # sector metadata + geo impact mappings
    routes/
      sector.py                 # "/" route (sector intelligence)
      geopolitics.py            # "/geopolitics" route
    services/
      news_fetcher.py           # Finnhub + NewsData fetch/normalize
      sentiment.py              # FinBERT sentiment + fallback
      event_classifier.py       # macro event detection
      market_history.py         # yfinance performance summary
      relevance_filter.py       # geopolitics relevance filtering
  templates/
    base.html
    index.html
    geopolitics.html
  static/
    brand/
      stocklytics-mark.svg
      stocklytics-wordmark.svg
  run.py
  requirements.txt
  .env.example
```

## Environment Variables

Create a `.env` file in the project root:

```env
FINNHUB_API_KEY=your_finnhub_api_key_here
NEWSDATA_API_KEY=your_newsdata_api_key_here
```

Notes:
- `FINNHUB_API_KEY` is used by the sector route (`/`).
- `NEWSDATA_API_KEY` is used by the geopolitics route (`/geopolitics`).

## Local Setup

1. Create a virtual environment.
2. Activate it.
3. Install dependencies.
4. Create `.env` from `.env.example`.
5. Run the app.

```bash
python -m venv .venv
.venv\Scripts\activate         # Windows PowerShell
pip install -r requirements.txt
python run.py
```

App URLs:
- `http://127.0.0.1:5000/`
- `http://127.0.0.1:5000/geopolitics`

## Route Behavior

### `/` Sector Intelligence

- Accepts:
- `GET /?query=<sector>`
- `POST /` with form field `query`
- Flow:
- Resolve sector alias/key
- Fetch sector news
- Run sentiment analysis
- Classify macro events
- Build market history summary
- Render `templates/index.html`

### `/geopolitics` Dashboard

- Fetches a broad geopolitical news pool.
- Applies relevance filtering with adaptive thresholds.
- Targets 10 articles and backfills to keep at least 7 when source data allows.
- Runs sentiment and event classification on filtered articles.
- Builds event impact cards and renders `templates/geopolitics.html`.

## NLP and Filtering Details

- Sentiment model: `ProsusAI/finbert`
- Fallback: keyword-based sentiment when model load/inference is unavailable.
- Relevance model: optional zero-shot classifier (`facebook/bart-large-mnli`) in `relevance_filter.py`.
- Relevance fallback: rule-based scoring when zero-shot model is unavailable.

## Production Notes

- `run.py` currently starts Flask with `debug=True`; set `debug=False` for production runs.
- Recommended deployment: run via Gunicorn/Waitress behind a reverse proxy.
- Keep API keys out of source control (`.env` is ignored; use `.env.example` for template).

## Troubleshooting

- No sector/news results:
- Verify API keys in `.env`
- Check provider quotas and connectivity
- NLP model load slow/fails:
- First run may download models
- App automatically falls back to keyword logic
- Geopolitics feed too strict:
- Adjust thresholds in `app/routes/geopolitics.py`
- Tune rules in `app/services/relevance_filter.py`

## License

Add your preferred license file (`LICENSE`) before publishing publicly.
