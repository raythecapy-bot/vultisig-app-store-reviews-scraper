from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from models import Review, ReviewStore


def _stars(rating: int) -> str:
    return "⭐" * max(0, min(5, rating))


def _truncate(text: str, max_len: int = 200) -> str:
    text = (text or "").strip()
    if len(text) <= max_len:
        return text

    if max_len <= 1:
        return "…"[:max_len]

    return text[: max_len - 1].rstrip() + "…"


def _store_label(store: ReviewStore) -> str:
    if store == ReviewStore.ios:
        return "iOS"
    if store == ReviewStore.android:
        return "Android"
    return str(store)


def format_telegram_digest(reviews: list[Review]) -> str:
    """Format a Telegram-friendly digest message for new app reviews.

    Returns an empty string when there are no reviews.
    """

    if not reviews:
        return ""

    avg = sum(r.rating for r in reviews) / len(reviews)
    lines: list[str] = [f"{len(reviews)} new reviews (avg {avg:.1f} stars)"]

    by_store: dict[ReviewStore, list[Review]] = defaultdict(list)
    for review in reviews:
        by_store[review.store].append(review)

    def render_store(store: ReviewStore, store_reviews: Iterable[Review]) -> None:
        store_reviews = list(store_reviews)
        if not store_reviews:
            return

        lines.append("")
        lines.append(f"{_store_label(store)}")
        lines.append("-" * len(_store_label(store)))

        for r in store_reviews:
            warning = "⚠️ " if r.rating <= 2 else ""
            author = (r.author or "").strip() or "Unknown"
            title = (r.title or "").strip()
            body = _truncate(r.body or "", 200)

            header_parts = [f"{warning}{_stars(r.rating)}"]
            header_parts.append(f"by {author}")
            if title:
                header_parts.append(f"— {title}")

            lines.append(" ".join(header_parts))
            if body:
                lines.append(body)

    # Deterministic ordering: iOS then Android
    render_store(ReviewStore.ios, by_store.get(ReviewStore.ios, []))
    render_store(ReviewStore.android, by_store.get(ReviewStore.android, []))

    return "\n".join(lines).strip()
