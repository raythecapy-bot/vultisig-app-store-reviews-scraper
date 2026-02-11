from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from google_play_scraper import Sort, reviews

from models import Review, ReviewStore

logger = logging.getLogger(__name__)


class GooglePlayScraper:
    def __init__(self, app_id: str = "com.vultisig.wallet") -> None:
        self.app_id = app_id

    def fetch_reviews(self, count: int = 100) -> list[Review]:
        """Fetch recent reviews from Google Play.

        Returns an empty list on failure.
        """

        try:
            result, _token = reviews(
                self.app_id,
                lang="en",
                country="us",
                sort=Sort.NEWEST,
                count=count,
            )
        except Exception:
            logger.exception("Failed to fetch Google Play reviews for %s", self.app_id)
            return []

        mapped: list[Review] = []
        for r in result:
            try:
                mapped.append(_map_google_review(r))
            except Exception:
                logger.exception("Failed to map Google Play review: %r", r)

        return mapped


def _map_google_review(raw: dict[str, Any]) -> Review:
    # google_play_scraper review object keys include:
    # reviewId, userName, score, content, at
    at = raw.get("at")
    if not isinstance(at, datetime):
        raise TypeError(f"Invalid 'at' field: {at!r}")

    return Review(
        store=ReviewStore.android,
        review_id=str(raw.get("reviewId", "")),
        author=str(raw.get("userName", "")),
        rating=int(raw.get("score")),
        title="",
        body=str(raw.get("content", "")),
        date=at,
    )
