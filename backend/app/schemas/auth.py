from pydantic import BaseModel


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    oauth_provider: str
    zotero_api_key: str | None = None
    zotero_user_id: str | None = None

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    display_name: str | None = None
    zotero_api_key: str | None = None
    zotero_user_id: str | None = None
