from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class PaperResponse(BaseModel):
    id: UUID
    title: str
    authors: list[dict] | None = None
    abstract: str | None = None
    doi: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    feed_id: UUID | None = None
    is_read: bool = False
    is_starred: bool = False

    model_config = {"from_attributes": True}


class TimelineItem(BaseModel):
    id: UUID
    title: str
    authors: list[dict] | None = None
    abstract: str | None = None
    doi: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    source_type: str  # "rss", "recommendation", "pdf_upload"
    source_name: str  # Feed title, or "Lab Name > Recommendation", or "Lab Name > PDF"
    is_read: bool = False
    is_starred: bool = False
    is_dismissed: bool = False
    is_in_reading_list: bool = False
    # Recommendation-specific
    recommended_by: str | None = None
    recommendation_note: str | None = None
    # PDF-specific
    pdf_id: UUID | None = None
    timestamp: datetime  # Sort key: published_at for RSS, created_at for recommendations/PDFs
    # Classification & access
    categories: list[str] | None = None  # arXiv categories, subject tags, etc.
    full_text_url: str | None = None  # Direct PDF/full-text URL from feed or arXiv


class TimelineResponse(BaseModel):
    items: list[TimelineItem]
    next_cursor: str | None = None
    has_more: bool = False
    last_visited_at: str | None = None


class PaperStateUpdate(BaseModel):
    is_read: bool | None = None
    is_starred: bool | None = None
    is_dismissed: bool | None = None
    is_in_reading_list: bool | None = None


class PaperStateResponse(BaseModel):
    paper_id: UUID
    is_read: bool
    is_starred: bool
    is_dismissed: bool
    is_in_reading_list: bool
