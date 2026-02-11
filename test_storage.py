from __future__ import annotations

from datetime import datetime, timezone

from models import Review, ReviewStore
from storage import ReviewStorage


def _review(review_id: str, *, rating: int = 5, title: str = "t") -> Review:
    return Review(
        store=ReviewStore.ios,
        author="alice",
        rating=rating,
        title=title,
        body="body",
        date=datetime(2026, 2, 11, 12, 0, tzinfo=timezone.utc),
        review_id=review_id,
    )


def test_load_reviews_empty_when_missing(tmp_path):
    s = ReviewStorage(tmp_path / "data")
    assert s.load_reviews() == []


def test_save_and_load_reviews_roundtrip(tmp_path):
    s = ReviewStorage(tmp_path / "data")
    reviews = [_review("1"), _review("2", rating=3, title="ok")]
    s.save_reviews(reviews)

    loaded = s.load_reviews()
    assert [r.review_id for r in loaded] == ["1", "2"]
    assert loaded[0].rating == 5
    assert loaded[1].rating == 3


def test_add_reviews_dedup_by_review_id(tmp_path):
    s = ReviewStorage(tmp_path / "data")

    first = [_review("a"), _review("b")]
    new1 = s.add_reviews(first)
    assert [r.review_id for r in new1] == ["a", "b"]

    # Repeat one old and add one new
    second = [_review("b"), _review("c")]
    new2 = s.add_reviews(second)
    assert [r.review_id for r in new2] == ["c"]

    all_reviews = s.load_reviews()
    assert {r.review_id for r in all_reviews} == {"a", "b", "c"}


def test_get_seen_ids_returns_previous(tmp_path):
    s = ReviewStorage(tmp_path / "data")
    assert s.get_seen_ids() == set()

    s.save_seen_ids({"x", "y"})
    seen = s.get_seen_ids()
    assert seen == {"x", "y"}


def test_seen_ids_capped_at_10000(tmp_path):
    s = ReviewStorage(tmp_path / "data")

    ids = {str(i) for i in range(15000)}
    s.save_seen_ids(ids)

    loaded = s.get_seen_ids()
    assert len(loaded) == 10000
