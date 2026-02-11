from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import api
from models import Review, ReviewStore
from storage import ReviewStorage


def _r(
    review_id: str,
    *,
    store: ReviewStore,
    rating: int,
    date: datetime,
    author: str = "alice",
    title: str = "",
    body: str = "body",
) -> Review:
    return Review(
        store=store,
        review_id=review_id,
        author=author,
        rating=rating,
        title=title,
        body=body,
        date=date,
    )


@pytest.fixture
def client(tmp_path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # Ensure API uses an isolated temp data directory.
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(api, "DATA_DIR", data_dir)

    return TestClient(api.app)


def test_post_scrape_dedup_and_returns_message(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    now = datetime(2026, 2, 11, 12, 0, tzinfo=timezone.utc)

    class FakeIOS:
        def __init__(self, *args, **kwargs) -> None:  # noqa: ANN001,ANN002
            return None

        def fetch_reviews(self, count: int = 100):  # noqa: ANN001
            return [_r("ios-1", store=ReviewStore.ios, rating=2, date=now, title="Bug")]

    class FakeAndroid:
        def __init__(self, *args, **kwargs) -> None:  # noqa: ANN001,ANN002
            return None

        def fetch_reviews(self, count: int = 100):  # noqa: ANN001
            return [_r("and-1", store=ReviewStore.android, rating=5, date=now)]

    monkeypatch.setattr(api, "AppStoreScraper", FakeIOS)
    monkeypatch.setattr(api, "GooglePlayScraper", FakeAndroid)

    # First scrape: both are new
    resp1 = client.post("/scrape")
    assert resp1.status_code == 200
    data1 = resp1.json()

    assert data1["status"] == "ok"
    assert data1["new_count"] == 2
    assert data1["total_stored"] == 2
    assert "new reviews" in data1["message"]
    assert len(data1["reviews"]) == 2

    # Second scrape: should dedupe and return no new reviews
    resp2 = client.post("/scrape")
    data2 = resp2.json()
    assert data2["new_count"] == 0
    assert data2["total_stored"] == 2
    assert data2["message"] == ""
    assert data2["reviews"] == []


def test_get_latest_sorted_desc(client: TestClient) -> None:
    storage = ReviewStorage(api.DATA_DIR)
    storage.save_reviews(
        [
            _r(
                "old",
                store=ReviewStore.ios,
                rating=4,
                date=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
            ),
            _r(
                "new",
                store=ReviewStore.android,
                rating=5,
                date=datetime(2026, 2, 11, 12, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    resp = client.get("/reviews/latest?limit=50")
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "ok"
    assert data["count"] == 2
    ids = [r["review_id"] for r in data["reviews"]]
    assert ids == ["new", "old"]


def test_get_stats_avg_and_counts(client: TestClient) -> None:
    storage = ReviewStorage(api.DATA_DIR)
    storage.save_reviews(
        [
            _r(
                "a",
                store=ReviewStore.ios,
                rating=1,
                date=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
            ),
            _r(
                "b",
                store=ReviewStore.ios,
                rating=5,
                date=datetime(2026, 2, 2, 12, 0, tzinfo=timezone.utc),
            ),
            _r(
                "c",
                store=ReviewStore.android,
                rating=3,
                date=datetime(2026, 2, 3, 12, 0, tzinfo=timezone.utc),
            ),
        ]
    )

    resp = client.get("/reviews/stats")
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "ok"
    assert data["total_reviews"] == 3

    assert abs(data["avg_rating"] - 3.0) < 1e-6

    # JSON object keys become strings
    assert data["count_by_star"]["1"] == 1
    assert data["count_by_star"]["3"] == 1
    assert data["count_by_star"]["5"] == 1

    assert data["count_by_store"]["ios"] == 2
    assert data["count_by_store"]["android"] == 1

    assert data["newest_review_date"].startswith("2026-02-03")
    assert data["oldest_review_date"].startswith("2026-02-01")
