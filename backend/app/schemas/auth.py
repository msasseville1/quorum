from uuid import UUID

from pydantic import BaseModel


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    display_name: str


class UserResponse(BaseModel):
    id: UUID
    email: str
    display_name: str
    oauth_provider: str | None = None
    is_admin: bool = False
    zotero_api_key: str | None = None
    zotero_user_id: str | None = None
    libkey_library_id: str | None = None
    ezproxy_prefix: str | None = None
    openurl_base: str | None = None

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    display_name: str | None = None
    zotero_api_key: str | None = None
    zotero_user_id: str | None = None
    libkey_library_id: str | None = None
    ezproxy_prefix: str | None = None
    openurl_base: str | None = None
