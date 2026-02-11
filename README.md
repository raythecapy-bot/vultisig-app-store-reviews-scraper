# App Store Reviews Scraper (Vultisig)

Scrapes iOS App Store and Google Play Store reviews for the **Vultisig** app and returns a Telegram-friendly daily digest.

This service is designed to be triggered by n8n/cron (e.g. once per day). It tracks previously-seen reviews in local JSON files so each run only returns *new* reviews.

## Overview

| Property | Value |
|----------|-------|
| **Service** | app-store-reviews |
| **Port** | 8103 |
| **API Docs** | http://localhost:8103/docs |
| **Restart Policy** | `unless-stopped` |
| **Docker Network** | `giga-network` |

## Tech Stack

- Python **3.12**
- FastAPI + Uvicorn
- `httpx`, `beautifulsoup4`
- Scrapers:
  - `google-play-scraper` (Android)
  - `app-store-scraper` (iOS)
- Local JSON storage in `data/`

## What It Scrapes

- **Google Play Store**: `com.vultisig.wallet`
- **iOS App Store**: searches by app name (`vultisig`) via `app-store-scraper`

Each review includes:

- `store`: `ios` or `android`
- `author`
- `rating`: `1`..`5`
- `title`
- `body`
- `date` (ISO string)
- `review_id` (used for dedupe)

## Quick Start (Local)

```bash
cd /home/paaao/Giga/repos/scrapers/vultisig/app-store-reviews

# Create venv (recommended)
python3.12 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

# Run API
uvicorn api:app --host 0.0.0.0 --port 8103

# Health check
curl http://localhost:8103/
```

## Docker

### Run with docker-compose

```bash
cd /home/paaao/Giga/repos/scrapers/vultisig/app-store-reviews

# Create the network once (if it doesn't exist)
docker network create giga-network || true

# Build + run
docker-compose up -d --build

# Health check
curl http://localhost:8103/
```

### Stop

```bash
docker-compose down
```

## Data Storage

The service persists review history in `data/`:

- `data/reviews.json` — all stored reviews (newest-first)
- `data/seen_ids.json` — set of seen `review_id` values (trimmed to last 10,000 IDs)

These files are used so `/scrape` only returns *truly new* reviews.

## Telegram Integration

`POST /scrape` returns a `message` field which is a Telegram-ready digest:

- Grouped by store (iOS / Android)
- Star rating rendered as emojis
- 1–2 star reviews are highlighted prominently
- Includes a summary line: `X new reviews (avg Y.Y stars)`

This is meant to be forwarded by n8n (or any webhook runner) to Telegram.

## API

### `GET /` — Health check

```bash
curl http://localhost:8103/
```

Example response:

```json
{
  "status": "ok",
  "service": "app-store-reviews",
  "timestamp": "2026-02-11T17:00:00.000000"
}
```

### `POST /scrape` — Scrape both stores for new reviews

Scrapes iOS and Android, dedupes against `data/seen_ids.json`, stores new reviews, and returns a Telegram digest.

```bash
curl -X POST http://localhost:8103/scrape
```

Example response (shape):

```json
{
  "status": "ok",
  "scraped_at": "2026-02-11T17:00:00.000000",
  "new_count": 2,
  "total_stored": 125,
  "message": "2 new reviews (avg 4.5 ⭐)\n\n...",
  "reviews": [
    {
      "store": "android",
      "author": "Some User",
      "rating": 5,
      "title": "Great",
      "body": "Love it",
      "date": "2026-02-10T00:00:00",
      "review_id": "android:..."
    }
  ]
}
```

### `GET /reviews/latest` — Fetch latest stored reviews

Query params:
- `limit` (default `50`, min `1`, max `500`)

```bash
curl "http://localhost:8103/reviews/latest?limit=10"
```

Example response (shape):

```json
{
  "status": "ok",
  "count": 10,
  "limit": 10,
  "reviews": [
    {
      "store": "ios",
      "author": "Jane",
      "rating": 4,
      "title": "Solid",
      "body": "Works well",
      "date": "2026-02-09T00:00:00",
      "review_id": "ios:..."
    }
  ]
}
```

### `GET /reviews/stats` — Summary stats

Computes stats across all stored reviews.

- `avg_rating`: mean rating (rounded to 3 decimals)
- `count_by_star`: distribution of 1..5 star ratings
- `count_by_store`: `ios` vs `android`
- `count_by_sentiment`:
  - `positive`: rating 4–5
  - `neutral`: rating 3
  - `negative`: rating 1–2

```bash
curl http://localhost:8103/reviews/stats
```

Example response (shape):

```json
{
  "status": "ok",
  "total_reviews": 125,
  "avg_rating": 4.312,
  "count_by_star": {"1": 3, "2": 2, "3": 10, "4": 40, "5": 70},
  "count_by_store": {"ios": 60, "android": 65},
  "count_by_sentiment": {"positive": 110, "neutral": 10, "negative": 5},
  "newest_review_date": "2026-02-10T00:00:00",
  "oldest_review_date": "2025-08-01T00:00:00"
}
```

## Environment Variables

None required.

## Development

### Run tests

```bash
source .venv/bin/activate
pytest -q
```

### Lint / typecheck

This project does not currently include a dedicated linter/typechecker config. At minimum, you can sanity-check imports:

```bash
python -m compileall .
```
