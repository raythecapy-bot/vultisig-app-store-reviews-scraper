from __future__ import annotations

import json
from pathlib import Path

from models import Review


class ReviewStorage:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.reviews_file = self.data_dir / "reviews.json"
        self.seen_ids_file = self.data_dir / "seen_ids.json"

    def load_reviews(self) -> list[Review]:
        if not self.reviews_file.exists():
            return []

        with open(self.reviews_file) as f:
            raw = json.load(f)

        if not raw:
            return []

        return [Review.model_validate(item) for item in raw]

    def save_reviews(self, reviews: list[Review]):
        payload = [r.model_dump(mode="json") for r in reviews]
        with open(self.reviews_file, "w") as f:
            json.dump(payload, f, indent=2)

    def get_seen_ids(self) -> set[str]:
        if not self.seen_ids_file.exists():
            return set()

        with open(self.seen_ids_file) as f:
            raw = json.load(f)

        if not raw:
            return set()

        return set(raw)

    def save_seen_ids(self, ids: set[str]):
        # Keep only last 10000 IDs to prevent unbounded growth (same as reddit-monitor).
        ids_list = list(ids)[-10000:]
        with open(self.seen_ids_file, "w") as f:
            json.dump(ids_list, f, indent=2)

    def add_reviews(self, new_reviews: list[Review]) -> list[Review]:
        """Add reviews, dedupe by review_id, persist to disk.

        Returns only truly new reviews.
        """

        existing_reviews = self.load_reviews()
        seen_ids = self.get_seen_ids()

        truly_new: list[Review] = []
        for review in new_reviews:
            if review.review_id in seen_ids:
                continue
            truly_new.append(review)
            seen_ids.add(review.review_id)

        if not truly_new:
            return []

        # Append and sort newest-first (by date) for easier querying.
        all_reviews = existing_reviews + truly_new
        all_reviews.sort(key=lambda r: r.date, reverse=True)

        self.save_reviews(all_reviews)
        self.save_seen_ids(seen_ids)

        return truly_new
