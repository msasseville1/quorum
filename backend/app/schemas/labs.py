from datetime import datetime

from pydantic import BaseModel


class LabCreate(BaseModel):
    name: str
    description: str | None = None


class LabResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    created_by: str
    created_at: datetime
    member_count: int = 0

    model_config = {"from_attributes": True}


class LabListResponse(BaseModel):
    labs: list[LabResponse]


class LabMemberResponse(BaseModel):
    user_id: str
    display_name: str
    email: str
    role: str
    joined_at: datetime


class LabInviteResponse(BaseModel):
    token: str
    invite_url: str
    expires_at: datetime


class LabFeedAdd(BaseModel):
    url: str
