from __future__ import annotations

import builtins
import logging
from datetime import datetime, timezone
from typing import Any

import pytest

import scrapers
from models import ReviewStore


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeClient:
    def __init__(self, routes: dict[str, dict[str, Any]], **_kwargs: Any) -> None:
        self.routes = routes

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, *_args: Any) -> None:
        return None

    def get(self, url: str, **_kwargs: Any) -> _FakeResponse:
        payload = self.routes.get(url)
        if payload is None:
            raise RuntimeError(f"No fake route for {url}")
        return _FakeResponse(payload)


def _block_app_store_scraper(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any):  # type: ignore[no-untyped-def]
        if name == "app_store_scraper":
            raise ImportError("blocked")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)


def test_app_store_scraper_fetch_reviews_maps_fields_from_rss(monkeypatch: pytest.MonkeyPatch) -> None:
    _block_app_store_scraper(monkeypatch)

    rss_url = "https://itunes.apple.com/rss/customerreviews/id=123/sortBy=mostRecent/json"

    fake = _FakeClient(
        routes={
            rss_url: {
                "feed": {
                    "entry": [
                        {"id": {"label": "app-metadata"}},
                        {
                            "id": {"label": "review-1"},
                            "author": {"name": {"label": "alice"}},
                            "im:rating": {"label": "2"},
                            "title": {"label": "Bug"},
                            "content": {"label": "Crashes"},
                            "updated": {"label": "2026-02-11T12:00:00Z"},
                        },
                    ]
                }
            }
        }
    )

    monkeypatch.setattr(scrapers.httpx, "Client", lambda **kwargs: fake)

    s = scrapers.AppStoreScraper(app_name="vultisig", app_id=123, country="us")
    out = s.fetch_reviews(count=10)

    assert len(out) == 1
    r = out[0]
    assert r.store == ReviewStore.ios
    assert r.review_id == "review-1"
    assert r.author == "alice"
    assert r.rating == 2
    assert r.title == "Bug"
    assert r.body == "Crashes"
    assert r.date == datetime(2026, 2, 11, 12, 0, tzinfo=timezone.utc)


def test_app_store_scraper_find_app_id_via_search(monkeypatch: pytest.MonkeyPatch) -> None:
    _block_app_store_scraper(monkeypatch)

    search_url = "https://itunes.apple.com/search"

    fake = _FakeClient(
        routes={
            search_url: {
                "resultCount": 2,
                "results": [
                    {"trackName": "Not Vultisig", "trackId": 999},
                    {"trackName": "Vultisig", "trackId": 123},
                ],
            }
        }
    )

    monkeypatch.setattr(scrapers.httpx, "Client", lambda **kwargs: fake)

    s = scrapers.AppStoreScraper(app_name="Vultisig")
    app_id = s._find_app_id_via_search()

    assert app_id == 123
    assert s.app_id == 123


def test_app_store_scraper_fetch_reviews_handles_exception(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    _block_app_store_scraper(monkeypatch)

    class BoomClient:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        def __enter__(self) -> "BoomClient":
            return self

        def __exit__(self, *_args: Any) -> None:
            return None

        def get(self, *_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("nope")

    monkeypatch.setattr(scrapers.httpx, "Client", BoomClient)

    caplog.set_level(logging.ERROR)

    s = scrapers.AppStoreScraper(app_name="vultisig", app_id=123)
    out = s.fetch_reviews(count=10)

    assert out == []
    assert any("Failed to fetch iOS reviews" in rec.getMessage() or "Failed to find iOS app id" in rec.getMessage() for rec in caplog.records)
