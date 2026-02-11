from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ReviewStore(str, Enum):
    ios = "ios"
    android = "android"


class Review(BaseModel):
    store: ReviewStore
    author: str = ""
    rating: int = Field(ge=1, le=5)
    title: str = ""
    body: str = ""
    date: datetime
    review_id: str
