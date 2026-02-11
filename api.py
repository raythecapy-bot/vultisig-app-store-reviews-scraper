#!/usr/bin/env python3
"""
FastAPI wrapper for App Store Reviews scraper.
Provides HTTP endpoints for n8n integration.

Usage:
    uvicorn api:app --host 0.0.0.0 --port 8103
"""

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query

from formatter import format_telegram_digest
from scrapers import AppStoreScraper, GooglePlayScraper
from storage import ReviewStorage


# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"


def get_storage() -> ReviewStorage:
    # Ensure data dir exists
    DATA_DIR.mkdir(exist_ok=True)
    return ReviewStorage(DATA_DIR)


# FastAPI app
app = FastAPI(
    title="App Store Reviews API",
    description="Scrape iOS App Store and Google Play Store reviews for Vultisig",
    version="1.0.0",
)


@app.get("/")
async def health() -> dict[str, Any]:
    """Health check."""
    return {
        "status": "ok",
        "service": "app-store-reviews",
        "timestamp": datetime.now().isoformat(),
    }


@app.post("/scrape")
def scrape() -> dict[str, Any]:
    """Scrape both stores, persist truly new reviews, and return a Telegram digest."""

    scraped_at = datetime.now().isoformat()

    ios = AppStoreScraper(app_name="vultisig")
    android = GooglePlayScraper(app_id="com.vultisig.wallet")

    ios_reviews = ios.fetch_reviews()
    android_reviews = android.fetch_reviews()

    storage = get_storage()
    new_reviews = storage.add_reviews(ios_reviews + android_reviews)

    message = format_telegram_digest(new_reviews)
    total_stored = len(storage.load_reviews())

    return {
        "status": "ok",
        "scraped_at": scraped_at,
        "new_count": len(new_reviews),
        "total_stored": total_stored,
        "message": message,
        "reviews": [r.model_dump(mode="json") for r in new_reviews],
    }


@app.get("/reviews/latest")
def latest_reviews(limit: int = Query(50, ge=1, le=500)) -> dict[str, Any]:
    storage = get_storage()
    reviews = storage.load_reviews()
    reviews.sort(key=lambda r: r.date, reverse=True)
    sliced = reviews[:limit]

    return {
        "status": "ok",
        "count": len(sliced),
        "limit": limit,
        "reviews": [r.model_dump(mode="json") for r in sliced],
    }


@app.get("/reviews/stats")
def review_stats() -> dict[str, Any]:
    storage = get_storage()
    reviews = storage.load_reviews()

    total = len(reviews)
    if total:
        avg_rating = sum(r.rating for r in reviews) / total
        newest = max(r.date for r in reviews)
        oldest = min(r.date for r in reviews)
    else:
        avg_rating = 0.0
        newest = None
        oldest = None

    count_by_star: dict[int, int] = {i: 0 for i in range(1, 6)}
    count_by_store: dict[str, int] = {"ios": 0, "android": 0}
    count_by_sentiment: dict[str, int] = {"positive": 0, "neutral": 0, "negative": 0}

    for r in reviews:
        count_by_star[r.rating] = count_by_star.get(r.rating, 0) + 1
        count_by_store[r.store.value] = count_by_store.get(r.store.value, 0) + 1

        if r.rating >= 4:
            count_by_sentiment["positive"] += 1
        elif r.rating == 3:
            count_by_sentiment["neutral"] += 1
        else:
            count_by_sentiment["negative"] += 1

    return {
        "status": "ok",
        "total_reviews": total,
        "avg_rating": round(avg_rating, 3),
        "count_by_star": count_by_star,
        "count_by_store": count_by_store,
        "count_by_sentiment": count_by_sentiment,
        "newest_review_date": newest.isoformat() if newest else None,
        "oldest_review_date": oldest.isoformat() if oldest else None,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8103)
