from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class PdfUploadResponse(BaseModel):
    id: UUID
    original_filename: str
    paper_id: UUID | None = None
    paper_title: str | None = None
    uploaded_by: UUID
    uploader_name: str
    created_at: datetime

    model_config = {"from_attributes": True}
