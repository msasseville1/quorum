from pydantic import BaseModel


class JournalEntry(BaseModel):
    name: str
    publisher: str
    feed_url: str
    alternate_feeds: dict[str, str] | None = None
    category_id: str | None = None
    category_name: str | None = None


class CategorySummary(BaseModel):
    id: str
    name: str
    description: str
    journal_count: int


class CategoryDetail(BaseModel):
    id: str
    name: str
    description: str
    journals: list[JournalEntry]


class CategoryListResponse(BaseModel):
    categories: list[CategorySummary]


class JournalSearchResponse(BaseModel):
    query: str
    results: list[JournalEntry]
