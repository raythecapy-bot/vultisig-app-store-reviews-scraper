from __future__ import annotations

from datetime import datetime, timezone

from formatter import format_telegram_digest
from models import Review, ReviewStore


def _review(
    *,
    store: ReviewStore,
    rating: int,
    author: str = "Alice",
    title: str = "",
    body: str = "Body",
    review_id: str = "r1",
) -> Review:
    return Review(
        store=store,
        author=author,
        rating=rating,
        title=title,
        body=body,
        date=datetime(2026, 2, 11, 12, 0, 0, tzinfo=timezone.utc),
        review_id=review_id,
    )


def test_format_telegram_digest_empty_list_returns_empty_string() -> None:
    assert format_telegram_digest([]) == ""


def test_format_telegram_digest_summary_and_grouping_and_stars() -> None:
    reviews = [
        _review(store=ReviewStore.ios, rating=5, author="A", title="Great", body="Love it", review_id="1"),
        _review(store=ReviewStore.android, rating=3, author="B", title="Ok", body="Fine", review_id="2"),
        _review(store=ReviewStore.android, rating=4, author="C", title="Nice", body="Good", review_id="3"),
    ]

    msg = format_telegram_digest(reviews)

    assert msg.startswith("3 new reviews (avg 4.0 stars)")
    assert "\niOS\n---" in msg
    assert "\nAndroid\n-------" in msg

    # stars rendered
    assert "⭐⭐⭐⭐⭐" in msg
    assert "⭐⭐⭐" in msg


def test_format_telegram_digest_highlights_negative_reviews() -> None:
    reviews = [
        _review(store=ReviewStore.ios, rating=2, author="Neg", title="Bad", body="Doesn't work", review_id="n1"),
        _review(store=ReviewStore.ios, rating=1, author="Neg2", title="Awful", body="Crash", review_id="n2"),
    ]

    msg = format_telegram_digest(reviews)
    assert "⚠️" in msg
    # both reviews should be highlighted
    assert msg.count("⚠️") == 2


def test_format_telegram_digest_truncates_body() -> None:
    long_body = "x" * 500
    reviews = [_review(store=ReviewStore.android, rating=5, body=long_body, review_id="t1")]

    msg = format_telegram_digest(reviews)

    # Body should be at most ~200 chars + ellipsis.
    # Our truncation uses an ellipsis as the last char, total length 200.
    assert "…" in msg

    body_line = msg.splitlines()[-1]
    assert len(body_line) == 200
    assert body_line.endswith("…")
