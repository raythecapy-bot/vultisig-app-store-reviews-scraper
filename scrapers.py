from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx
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


class AppStoreScraper:
    """Scrape iOS App Store reviews.

    Strategy:
    - Try `app_store_scraper` first (if installed + works).
    - Fall back to Apple's public RSS JSON feed.

    Returns an empty list on failure.
    """

    def __init__(
        self,
        app_name: str = "vultisig",
        app_id: int | None = None,
        country: str = "us",
    ) -> None:
        self.app_name = app_name
        self.app_id = app_id
        self.country = country

    def fetch_reviews(self, count: int = 100) -> list[Review]:
        try:
            app_id = self.app_id or self._find_app_id_via_search()
        except Exception:
            logger.exception("Failed to find iOS app id via iTunes Search API")
            return []

        # 1) Try app_store_scraper
        try:
            from app_store_scraper import AppStore  # type: ignore

            app = AppStore(country=self.country, app_name=self.app_name, app_id=app_id)
            app.review(how_many=count)
            raw_reviews = getattr(app, "reviews", [])
            if isinstance(raw_reviews, list) and raw_reviews:
                mapped: list[Review] = []
                for r in raw_reviews:
                    try:
                        mapped.append(_map_app_store_scraper_review(r))
                    except Exception:
                        logger.exception("Failed to map iOS review (package): %r", r)
                return mapped
        except Exception:
            # Fall back to RSS below.
            logger.info("app_store_scraper failed, falling back to RSS", exc_info=True)

        # 2) RSS fallback
        try:
            return self._fetch_reviews_via_rss(app_id=app_id, count=count)
        except Exception:
            logger.exception("Failed to fetch iOS reviews via RSS")
            return []

    def _find_app_id_via_search(self) -> int:
        """Resolve app id using iTunes Search API."""

        url = "https://itunes.apple.com/search"
        params = {"term": self.app_name, "entity": "software", "limit": 25}

        with httpx.Client(timeout=20) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        results = data.get("results") if isinstance(data, dict) else None
        if not isinstance(results, list) or not results:
            raise ValueError("No results from iTunes Search API")

        # Prefer exact-ish name match, otherwise first result.
        best: dict[str, Any] | None = None
        for r in results:
            if not isinstance(r, dict):
                continue
            track_name = str(r.get("trackName", "")).strip().lower()
            if track_name == self.app_name.strip().lower():
                best = r
                break
            if best is None and self.app_name.strip().lower() in track_name:
                best = r

        chosen = best or results[0]
        if not isinstance(chosen, dict):
            raise TypeError("Unexpected iTunes Search result type")

        track_id = chosen.get("trackId")
        if not isinstance(track_id, int):
            raise TypeError(f"Invalid trackId: {track_id!r}")

        self.app_id = track_id
        return track_id

    def _fetch_reviews_via_rss(self, app_id: int, count: int = 100) -> list[Review]:
        # RSS feed returns up to ~50 entries per page; we keep this simple for now.
        url = (
            f"https://itunes.apple.com/rss/customerreviews/id={app_id}/"
            "sortBy=mostRecent/json"
        )

        with httpx.Client(timeout=20) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()

        feed = data.get("feed") if isinstance(data, dict) else None
        if not isinstance(feed, dict):
            return []

        entries = feed.get("entry")
        if not isinstance(entries, list):
            return []

        # first entry is app metadata; reviews follow
        mapped: list[Review] = []
        for e in entries[1 : 1 + count]:
            if not isinstance(e, dict):
                continue
            try:
                mapped.append(_map_apple_rss_entry(e))
            except Exception:
                logger.exception("Failed to map iOS review (rss): %r", e)

        return mapped


def _map_app_store_scraper_review(raw: dict[str, Any]) -> Review:
    # app_store_scraper review keys often include:
    # review_id, userName, rating, title, review, date
    dt = raw.get("date")
    if not isinstance(dt, datetime):
        raise TypeError(f"Invalid 'date' field: {dt!r}")

    return Review(
        store=ReviewStore.ios,
        review_id=str(raw.get("review_id", "")),
        author=str(raw.get("userName", "")),
        rating=int(raw.get("rating")),
        title=str(raw.get("title", "")),
        body=str(raw.get("review", "")),
        date=dt,
    )


def _parse_iso_datetime(value: str) -> datetime:
    v = value.strip()
    if v.endswith("Z"):
        v = v[:-1] + "+00:00"
    return datetime.fromisoformat(v)


def _map_apple_rss_entry(entry: dict[str, Any]) -> Review:
    def _get(path: list[str]) -> Any:
        cur: Any = entry
        for p in path:
            if not isinstance(cur, dict):
                return None
            cur = cur.get(p)
        return cur

    review_id = _get(["id", "label"])
    author = _get(["author", "name", "label"])
    rating = _get(["im:rating", "label"])
    title = _get(["title", "label"])
    body = _get(["content", "label"])
    updated = _get(["updated", "label"])

    if not isinstance(updated, str):
        raise TypeError(f"Invalid updated field: {updated!r}")

    return Review(
        store=ReviewStore.ios,
        review_id=str(review_id or ""),
        author=str(author or ""),
        rating=int(rating),
        title=str(title or ""),
        body=str(body or ""),
        date=_parse_iso_datetime(updated),
    )
