from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class LabCreate(BaseModel):
    name: str
    description: str | None = None


class LabUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class LabResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    created_by: UUID
    created_at: datetime
    member_count: int = 0

    model_config = {"from_attributes": True}


class LabListResponse(BaseModel):
    labs: list[LabResponse]


class LabMemberResponse(BaseModel):
    user_id: UUID
    display_name: str
    email: str
    role: str
    joined_at: datetime


class LabInviteResponse(BaseModel):
    token: str
    invite_url: str
    expires_at: datetime


class LabFeedAdd(BaseModel):
    feed_id: UUID | None = None
    url: str | None = None


class LabRecommendationCreate(BaseModel):
    paper_id: UUID | None = None
    doi: str | None = None
    note: str | None = None


class LabRecommendationResponse(BaseModel):
    id: UUID
    paper_id: UUID
    paper_title: str
    recommended_by: UUID
    recommender_name: str
    note: str | None = None
    created_at: datetime
