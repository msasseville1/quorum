from datetime import datetime

from pydantic import BaseModel


class PdfUploadResponse(BaseModel):
    id: str
    original_filename: str
    paper_id: str | None = None
    paper_title: str | None = None
    uploaded_by: str
    uploader_name: str
    created_at: datetime

    model_config = {"from_attributes": True}
