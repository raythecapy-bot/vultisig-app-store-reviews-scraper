#!/usr/bin/env python3
"""
FastAPI wrapper for App Store Reviews scraper.
Provides HTTP endpoints for n8n integration.

Usage:
    uvicorn api:app --host 0.0.0.0 --port 8103
"""

from datetime import datetime
from pathlib import Path

from fastapi import FastAPI


# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

# Ensure data dir exists
DATA_DIR.mkdir(exist_ok=True)


# FastAPI app
app = FastAPI(
    title="App Store Reviews API",
    description="Scrape iOS App Store and Google Play Store reviews for Vultisig",
    version="1.0.0",
)


@app.get("/")
async def health():
    """Health check."""
    return {
        "status": "ok",
        "service": "app-store-reviews",
        "timestamp": datetime.now().isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8103)
