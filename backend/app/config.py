# backend/app/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://scholar:scholar@localhost:5432/scholarfeed"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expiry_days: int = 7
    refresh_token_expiry_days: int = 30

    # OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    orcid_client_id: str = ""
    orcid_client_secret: str = ""

    # App
    base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"
    pdf_storage_path: str = "/app/storage/pdfs"
    feed_poll_interval_minutes: int = 15

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
