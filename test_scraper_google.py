from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import pytest

import scrapers
from models import ReviewStore


def test_google_play_scraper_fetch_reviews_maps_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    called: dict[str, Any] = {}

    def fake_reviews(app_id: str, **kwargs: Any):  # type: ignore[no-untyped-def]
        called["app_id"] = app_id
        called["kwargs"] = kwargs
        return (
            [
                {
                    "reviewId": "r1",
                    "userName": "alice",
                    "score": 5,
                    "content": "Great app",
                    "at": datetime(2026, 2, 11, 12, 0, tzinfo=timezone.utc),
                }
            ],
            None,
        )

    monkeypatch.setattr(scrapers, "reviews", fake_reviews)

    s = scrapers.GooglePlayScraper(app_id="com.vultisig.wallet")
    out = s.fetch_reviews(count=1)

    assert called["app_id"] == "com.vultisig.wallet"
    assert called["kwargs"]["count"] == 1

    assert len(out) == 1
    r = out[0]
    assert r.store == ReviewStore.android
    assert r.review_id == "r1"
    assert r.author == "alice"
    assert r.rating == 5
    assert r.body == "Great app"
    assert r.date.year == 2026


def test_google_play_scraper_fetch_reviews_handles_exception(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def boom(*_args: Any, **_kwargs: Any):  # type: ignore[no-untyped-def]
        raise RuntimeError("nope")

    monkeypatch.setattr(scrapers, "reviews", boom)

    caplog.set_level(logging.ERROR)

    s = scrapers.GooglePlayScraper(app_id="com.vultisig.wallet")
    out = s.fetch_reviews(count=10)

    assert out == []
    assert any("Failed to fetch Google Play reviews" in rec.getMessage() for rec in caplog.records)
