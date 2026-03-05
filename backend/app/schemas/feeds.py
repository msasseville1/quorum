from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class FeedCreate(BaseModel):
    url: str


class FeedUpdate(BaseModel):
    title: str | None = None
    url: str | None = None
    poll_interval: int | None = None
    exclude_from_home: bool | None = None


class FeedResponse(BaseModel):
    id: UUID
    url: str
    title: str
    description: str | None = None
    feed_type: str
    last_polled_at: datetime | None = None
    error_count: int = 0
    poll_interval: int = 15
    exclude_from_home: bool = False

    model_config = {"from_attributes": True}


class FeedListResponse(BaseModel):
    feeds: list[FeedResponse]


class PaperInFeedResponse(BaseModel):
    id: UUID
    title: str
    authors: list[dict] | None = None
    abstract: str | None = None
    doi: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    is_read: bool = False
    is_starred: bool = False

    model_config = {"from_attributes": True}


class PaginatedPapersResponse(BaseModel):
    papers: list[PaperInFeedResponse]
    total: int
    page: int
    page_size: int
