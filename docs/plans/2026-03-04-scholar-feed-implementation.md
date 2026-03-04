# ScholarFeed Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a self-hosted research RSS reader with lab collaboration, Zotero integration, and PDF management.

**Architecture:** FastAPI monolith + React SPA + Celery workers, all containerized via Docker Compose. PostgreSQL for data, Redis for caching/broker.

**Tech Stack:** Python/FastAPI/SQLAlchemy/Celery, React/TypeScript, PostgreSQL 16, Redis 7, Docker Compose, authlib, pyzotero, pdf.js

---

## Phase 1: Project Scaffold & Infrastructure

### Task 1: Initialize Git Repository & Project Structure

**Files:**
- Create: `.gitignore`
- Create: `README.md`

**Step 1: Initialize git repo**

```bash
git init
```

**Step 2: Create .gitignore**

```gitignore
# Python
__pycache__/
*.py[cod]
*.egg-info/
.venv/
dist/

# Node
node_modules/
frontend/build/
frontend/dist/

# Environment
.env
.env.local
.env.production

# Storage
storage/pdfs/

# IDE
.vscode/
.idea/

# Docker
docker-compose.override.yml

# OS
.DS_Store
```

**Step 3: Create minimal README**

```markdown
# ScholarFeed

Self-hosted RSS reader for researchers. Aggregates academic paper feeds, supports lab collaboration, and integrates with Zotero.

## Development

See `docs/plans/` for architecture and implementation details.
```

**Step 4: Commit**

```bash
git add .gitignore README.md docs/
git commit -m "chore: initialize project with design docs"
```

---

### Task 2: Backend Project Setup

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`

**Step 1: Create backend directory structure**

```bash
mkdir -p backend/app/{models,schemas,api,services,tasks,utils}
mkdir -p backend/tests
touch backend/app/__init__.py
touch backend/app/models/__init__.py
touch backend/app/schemas/__init__.py
touch backend/app/api/__init__.py
touch backend/app/services/__init__.py
touch backend/app/tasks/__init__.py
touch backend/app/utils/__init__.py
touch backend/tests/__init__.py
```

**Step 2: Create pyproject.toml**

```toml
[project]
name = "scholar-feed"
version = "0.1.0"
description = "Research RSS reader with lab collaboration"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115.0",
    "uvicorn[standard]>=0.34.0",
    "sqlalchemy[asyncio]>=2.0.0",
    "asyncpg>=0.30.0",
    "alembic>=1.14.0",
    "pydantic>=2.0.0",
    "pydantic-settings>=2.0.0",
    "celery[redis]>=5.4.0",
    "redis>=5.0.0",
    "httpx>=0.28.0",
    "authlib>=1.4.0",
    "python-jose[cryptography]>=3.3.0",
    "feedparser>=6.0.0",
    "pyzotero>=1.5.0",
    "pymupdf>=1.25.0",
    "python-multipart>=0.0.18",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "pytest-cov>=6.0.0",
    "httpx>=0.28.0",
    "factory-boy>=3.3.0",
    "ruff>=0.8.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"

[tool.ruff]
target-version = "py312"
line-length = 100
```

**Step 3: Create config.py**

```python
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
```

**Step 4: Create main.py**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings

app = FastAPI(title="ScholarFeed", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
```

**Step 5: Verify it runs**

```bash
cd backend
pip install -e ".[dev]"
uvicorn app.main:app --reload
# Visit http://localhost:8000/api/health -> {"status": "ok"}
```

**Step 6: Commit**

```bash
git add backend/
git commit -m "feat: scaffold backend with FastAPI, config, and health endpoint"
```

---

### Task 3: Docker Compose Development Stack

**Files:**
- Create: `docker-compose.yml`
- Create: `backend/Dockerfile`
- Create: `.env.example`

**Step 1: Create backend Dockerfile**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

**Step 2: Create docker-compose.yml**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: scholar
      POSTGRES_PASSWORD: scholar
      POSTGRES_DB: scholarfeed
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  api:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./backend:/app
      - ./storage:/app/storage
    env_file: .env
    depends_on:
      - postgres
      - redis

  worker:
    build: ./backend
    command: celery -A app.tasks.celery_app worker --loglevel=info
    volumes:
      - ./backend:/app
      - ./storage:/app/storage
    env_file: .env
    depends_on:
      - postgres
      - redis

  beat:
    build: ./backend
    command: celery -A app.tasks.celery_app beat --loglevel=info
    volumes:
      - ./backend:/app
    env_file: .env
    depends_on:
      - redis

volumes:
  pgdata:
```

**Step 3: Create .env.example**

```env
DATABASE_URL=postgresql+asyncpg://scholar:scholar@postgres:5432/scholarfeed
REDIS_URL=redis://redis:6379/0
SECRET_KEY=change-me-in-production
BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:3000
PDF_STORAGE_PATH=/app/storage/pdfs

# OAuth (fill in your credentials)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
ORCID_CLIENT_ID=
ORCID_CLIENT_SECRET=
```

**Step 4: Create .env from example, create storage dir**

```bash
cp .env.example .env
mkdir -p storage/pdfs
```

**Step 5: Test docker-compose up**

```bash
docker compose up --build -d
# Verify: curl http://localhost:8000/api/health -> {"status": "ok"}
docker compose down
```

**Step 6: Commit**

```bash
git add docker-compose.yml backend/Dockerfile .env.example
git commit -m "feat: add Docker Compose dev stack with postgres, redis, api, worker, beat"
```

---

### Task 4: Database Models & Migrations

**Files:**
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/feed.py`
- Create: `backend/app/models/paper.py`
- Create: `backend/app/models/lab.py`
- Create: `backend/app/models/base.py`
- Create: `backend/app/db.py`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`

**Step 1: Create database session module**

```python
# backend/app/db.py
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(settings.database_url, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db():
    async with async_session() as session:
        yield session
```

**Step 2: Create base model**

```python
# backend/app/models/base.py
import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class UUIDMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
```

**Step 3: Create User model**

```python
# backend/app/models/user.py
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(255))
    oauth_provider: Mapped[str] = mapped_column(String(50))
    oauth_id: Mapped[str] = mapped_column(String(255), unique=True)
    zotero_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    zotero_user_id: Mapped[str | None] = mapped_column(String(50), nullable=True)

    subscriptions = relationship("UserSubscription", back_populates="user")
    lab_memberships = relationship("LabMembership", back_populates="user")
    paper_states = relationship("UserPaperState", back_populates="user")
```

**Step 4: Create Feed model**

```python
# backend/app/models/feed.py
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Feed(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "feeds"

    url: Mapped[str] = mapped_column(Text, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_polled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    poll_interval: Mapped[int] = mapped_column(Integer, default=15)
    feed_type: Mapped[str] = mapped_column(String(10), default="rss")
    error_count: Mapped[int] = mapped_column(Integer, default=0)

    papers = relationship("Paper", back_populates="feed")
    user_subscriptions = relationship("UserSubscription", back_populates="feed")
    lab_subscriptions = relationship("LabSubscription", back_populates="feed")


class UserSubscription(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "user_subscriptions"

    user_id: Mapped["uuid.UUID"] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    feed_id: Mapped["uuid.UUID"] = mapped_column(ForeignKey("feeds.id", ondelete="CASCADE"))

    user = relationship("User", back_populates="subscriptions")
    feed = relationship("Feed", back_populates="user_subscriptions")
```

Note: Add missing imports (`uuid`, `ForeignKey`) at the top:
```python
import uuid
from sqlalchemy import ForeignKey
```

**Step 5: Create Paper model**

```python
# backend/app/models/paper.py
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Paper(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "papers"

    feed_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("feeds.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(1000))
    authors: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    abstract: Mapped[str | None] = mapped_column(Text, nullable=True)
    doi: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True, index=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    feed = relationship("Feed", back_populates="papers")
    user_states = relationship("UserPaperState", back_populates="paper")


class UserPaperState(Base):
    __tablename__ = "user_paper_states"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    paper_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    is_starred: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user = relationship("User", back_populates="paper_states")
    paper = relationship("Paper", back_populates="user_states")
```

**Step 6: Create Lab model**

```python
# backend/app/models/lab.py
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Lab(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "labs"

    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    memberships = relationship("LabMembership", back_populates="lab")
    feed_subscriptions = relationship("LabSubscription", back_populates="lab")
    recommendations = relationship("LabRecommendation", back_populates="lab")
    pdf_uploads = relationship("PdfUpload", back_populates="lab")


class LabMembership(Base):
    __tablename__ = "lab_memberships"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), default="member")
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user = relationship("User", back_populates="lab_memberships")
    lab = relationship("Lab", back_populates="memberships")


class LabSubscription(UUIDMixin, Base):
    __tablename__ = "lab_subscriptions"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    feed_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("feeds.id", ondelete="CASCADE")
    )
    added_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    lab = relationship("Lab", back_populates="feed_subscriptions")
    feed = relationship("Feed", back_populates="lab_subscriptions")


class LabRecommendation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "lab_recommendations"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    paper_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("papers.id", ondelete="CASCADE")
    )
    recommended_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    lab = relationship("Lab", back_populates="recommendations")
    paper = relationship("Paper")
    recommender = relationship("User")


class LabInvite(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "lab_invites"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )

    lab = relationship("Lab")


class PdfUpload(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "pdf_uploads"

    lab_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("labs.id", ondelete="CASCADE")
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id")
    )
    file_path: Mapped[str] = mapped_column(Text)
    paper_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("papers.id"), nullable=True
    )
    original_filename: Mapped[str] = mapped_column(String(500))

    lab = relationship("Lab", back_populates="pdf_uploads")
    uploader = relationship("User")
    paper = relationship("Paper")
```

**Step 7: Update models __init__.py to re-export all models**

```python
# backend/app/models/__init__.py
from app.models.base import Base
from app.models.user import User
from app.models.feed import Feed, UserSubscription
from app.models.paper import Paper, UserPaperState
from app.models.lab import (
    Lab, LabMembership, LabSubscription,
    LabRecommendation, LabInvite, PdfUpload,
)

__all__ = [
    "Base", "User", "Feed", "UserSubscription",
    "Paper", "UserPaperState", "Lab", "LabMembership",
    "LabSubscription", "LabRecommendation", "LabInvite", "PdfUpload",
]
```

**Step 8: Initialize Alembic**

```bash
cd backend
alembic init alembic
```

Edit `backend/alembic/env.py` — set `target_metadata = Base.metadata` and configure async engine. Edit `backend/alembic.ini` — set `sqlalchemy.url` to use env var.

**Step 9: Generate initial migration**

```bash
alembic revision --autogenerate -m "initial schema"
```

**Step 10: Apply migration**

```bash
# With docker compose up (postgres running):
alembic upgrade head
```

**Step 11: Commit**

```bash
git add backend/app/models/ backend/app/db.py backend/alembic/ backend/alembic.ini
git commit -m "feat: add all database models and initial migration"
```

---

## Phase 2: Auth System

### Task 5: OAuth Implementation

**Files:**
- Create: `backend/app/api/auth.py`
- Create: `backend/app/services/auth.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/api/deps.py`
- Test: `backend/tests/test_auth.py`

**Step 1: Write test for JWT token creation and user lookup**

```python
# backend/tests/test_auth.py
import pytest
from app.services.auth import create_access_token, decode_token


def test_create_and_decode_token():
    user_id = "test-uuid-1234"
    token = create_access_token(user_id)
    payload = decode_token(token)
    assert payload["sub"] == user_id


def test_expired_token():
    token = create_access_token("test", expiry_minutes=-1)
    with pytest.raises(Exception):
        decode_token(token)
```

**Step 2: Run test, verify it fails**

```bash
pytest backend/tests/test_auth.py -v
```

**Step 3: Implement auth service**

```python
# backend/app/services/auth.py
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.config import settings


def create_access_token(user_id: str, expiry_minutes: int | None = None) -> str:
    if expiry_minutes is None:
        expiry_minutes = settings.jwt_expiry_days * 24 * 60
    expire = datetime.now(timezone.utc) + timedelta(minutes=expiry_minutes)
    return jwt.encode(
        {"sub": str(user_id), "exp": expire},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}")
```

**Step 4: Run test, verify it passes**

```bash
pytest backend/tests/test_auth.py -v
```

**Step 5: Implement auth dependency (get_current_user)**

```python
# backend/app/api/deps.py
from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models.user import User
from app.services.auth import decode_token


async def get_current_user(
    access_token: str | None = Cookie(None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = decode_token(access_token)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    result = await db.execute(select(User).where(User.id == payload["sub"]))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user
```

**Step 6: Implement OAuth routes**

```python
# backend/app/api/auth.py
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.models.user import User
from app.services.auth import create_access_token
from app.api.deps import get_current_user
from app.schemas.auth import UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])

oauth = OAuth()
# Register providers (Google, GitHub, ORCID) — configured via settings
oauth.register("google", ...)  # Full config in implementation
oauth.register("github", ...)
oauth.register("orcid", ...)


@router.get("/login/{provider}")
async def login(provider: str, request: Request):
    client = oauth.create_client(provider)
    redirect_uri = f"{settings.base_url}/api/auth/callback/{provider}"
    return await client.authorize_redirect(request, redirect_uri)


@router.get("/callback/{provider}")
async def callback(provider: str, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    client = oauth.create_client(provider)
    token = await client.authorize_access_token(request)
    user_info = await client.userinfo(token=token)

    # Find or create user
    result = await db.execute(
        select(User).where(User.oauth_provider == provider, User.oauth_id == str(user_info["sub"]))
    )
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            email=user_info["email"],
            display_name=user_info.get("name", user_info["email"]),
            oauth_provider=provider,
            oauth_id=str(user_info["sub"]),
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

    access_token = create_access_token(str(user.id))
    response = Response(status_code=302, headers={"Location": settings.frontend_url})
    response.set_cookie("access_token", access_token, httponly=True, samesite="lax", max_age=settings.jwt_expiry_days * 86400)
    return response


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserResponse)
async def update_me(updates: dict, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    allowed = {"display_name", "zotero_api_key", "zotero_user_id"}
    for key, value in updates.items():
        if key in allowed:
            setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    return {"status": "ok"}
```

**Step 7: Create auth schemas**

```python
# backend/app/schemas/auth.py
from pydantic import BaseModel


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    oauth_provider: str
    zotero_api_key: str | None = None
    zotero_user_id: str | None = None

    model_config = {"from_attributes": True}
```

**Step 8: Register auth router in main.py**

Add to `backend/app/main.py`:
```python
from app.api.auth import router as auth_router
app.include_router(auth_router)
```

**Step 9: Commit**

```bash
git add backend/app/api/ backend/app/services/ backend/app/schemas/ backend/tests/
git commit -m "feat: add OAuth auth system with JWT, Google/GitHub/ORCID providers"
```

---

## Phase 3: Core Feed & Paper APIs

### Task 6: Feed CRUD Service & API

**Files:**
- Create: `backend/app/services/feeds.py`
- Create: `backend/app/api/feeds.py`
- Create: `backend/app/schemas/feeds.py`
- Test: `backend/tests/test_feeds.py`

**Step 1: Write tests for feed subscription**

Test creating a feed from URL, listing user feeds, unsubscribing. Test that subscribing to the same URL reuses the Feed record.

**Step 2: Implement feed service**

- `subscribe(user_id, url)` — Fetch RSS, parse title, create or reuse Feed, create UserSubscription
- `list_user_feeds(user_id)` — Return feeds with subscription info
- `unsubscribe(user_id, feed_id)` — Delete UserSubscription (keep Feed if others subscribe)

**Step 3: Implement feed API routes**

- `GET /api/feeds` — list
- `POST /api/feeds` — subscribe (body: `{"url": "..."}`)
- `DELETE /api/feeds/{id}` — unsubscribe
- `GET /api/feeds/{id}/papers` — paginated papers

**Step 4: Run tests, commit**

```bash
git commit -m "feat: add feed subscription CRUD with API routes"
```

---

### Task 7: Paper API & Timeline Endpoint

**Files:**
- Create: `backend/app/services/papers.py`
- Create: `backend/app/api/papers.py`
- Create: `backend/app/schemas/papers.py`
- Test: `backend/tests/test_papers.py`

**Step 1: Write tests**

Test listing papers across feeds, pagination, filtering by read/starred. Test the timeline endpoint returning mixed source types.

**Step 2: Implement paper service**

- `list_papers(user_id, filters)` — Papers from user's subscriptions, paginated
- `get_timeline(user_id, cursor, filters)` — Union of RSS papers + lab recommendations + PDF uploads, cursor-based pagination, each with `source_type` field
- `update_state(user_id, paper_id, is_read, is_starred)` — Upsert UserPaperState
- `mark_all_read(user_id, filters)` — Bulk update

**Step 3: Implement paper API routes**

- `GET /api/papers` — paginated list
- `GET /api/papers/timeline` — mixed feed
- `GET /api/papers/{id}` — detail
- `PATCH /api/papers/{id}/state` — read/star

**Step 4: Run tests, commit**

```bash
git commit -m "feat: add paper API with timeline endpoint and read/star state"
```

---

## Phase 4: Lab Collaboration

### Task 8: Lab CRUD & Membership

**Files:**
- Create: `backend/app/services/labs.py`
- Create: `backend/app/api/labs.py`
- Create: `backend/app/schemas/labs.py`
- Test: `backend/tests/test_labs.py`

**Step 1: Write tests**

Test creating lab, adding members, role checks (only admin can manage), invite link generation/redemption, expiry.

**Step 2: Implement lab service**

- `create_lab(user_id, name, description)` — Create lab, add creator as admin
- `list_user_labs(user_id)` — Labs where user is member
- `add_feed(lab_id, feed_url, user_id)` — Subscribe lab to feed (admin only)
- `create_invite(lab_id, user_id)` — Generate invite token (admin only)
- `redeem_invite(token, user_id)` — Add user as member

**Step 3: Implement lab API routes**

All `/api/labs/...` endpoints from design doc.

**Step 4: Run tests, commit**

```bash
git commit -m "feat: add lab CRUD, membership, invites, and lab feed subscriptions"
```

---

### Task 9: Lab Recommendations

**Files:**
- Create: `backend/app/api/lab_recommendations.py`
- Test: `backend/tests/test_lab_recommendations.py`

**Step 1: Write tests**

Test recommending a paper (by paper_id or DOI), listing recommendations, deleting.

**Step 2: Implement routes**

- `POST /api/labs/{id}/recommendations` — Create recommendation
- `GET /api/labs/{id}/recommendations` — List with recommender info
- `DELETE /api/labs/{id}/recommendations/{rec_id}` — Remove

**Step 3: Run tests, commit**

```bash
git commit -m "feat: add lab paper recommendations"
```

---

## Phase 5: Background Jobs

### Task 10: Celery Setup & Feed Poller

**Files:**
- Create: `backend/app/tasks/celery_app.py`
- Create: `backend/app/tasks/feed_poller.py`
- Create: `backend/app/utils/feed_parser.py`
- Test: `backend/tests/test_feed_parser.py`

**Step 1: Write test for feed parser**

Test parsing an RSS XML string into Paper-compatible dicts. Test deduplication by DOI/URL.

**Step 2: Implement feed parser utility**

Use `feedparser` to parse RSS/Atom. Extract title, authors, abstract, DOI, URL, published date. Return list of dicts.

**Step 3: Create Celery app**

```python
# backend/app/tasks/celery_app.py
from celery import Celery
from app.config import settings

celery_app = Celery("scholarfeed", broker=settings.redis_url)
celery_app.conf.update(
    result_backend=settings.redis_url,
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    beat_schedule={
        "poll-feeds": {
            "task": "app.tasks.feed_poller.poll_all_feeds",
            "schedule": settings.feed_poll_interval_minutes * 60,
        },
    },
)
```

**Step 4: Implement feed poller task**

Query all feeds due for polling, fetch each, parse, create new Paper records (skip duplicates).

**Step 5: Run tests, commit**

```bash
git commit -m "feat: add Celery setup and scheduled feed polling"
```

---

### Task 11: PDF Upload & Metadata Extraction

**Files:**
- Create: `backend/app/tasks/pdf_processor.py`
- Create: `backend/app/utils/pdf_extractor.py`
- Create: `backend/app/api/lab_pdfs.py`
- Test: `backend/tests/test_pdf_extractor.py`

**Step 1: Write test for DOI extraction from text**

Test regex patterns for DOI extraction. Test CrossRef API metadata lookup.

**Step 2: Implement PDF extractor**

Use `pymupdf` to extract text from first 3 pages. Regex for DOI (`10.\d{4,}/...`). If DOI found, call CrossRef API for full metadata.

**Step 3: Implement PDF upload endpoint**

`POST /api/labs/{id}/pdfs` — Save file to storage, dispatch Celery task for metadata extraction.

**Step 4: Implement PDF serving endpoint**

`GET /api/labs/{id}/pdfs/{pdf_id}/file` — Serve PDF with proper Content-Type.

**Step 5: Run tests, commit**

```bash
git commit -m "feat: add PDF upload with metadata extraction via DOI/CrossRef"
```

---

## Phase 6: Zotero Integration

### Task 12: Zotero Push & Citation Export

**Files:**
- Create: `backend/app/services/zotero.py`
- Create: `backend/app/utils/citation_export.py`
- Create: `backend/app/api/zotero.py`
- Test: `backend/tests/test_citation_export.py`

**Step 1: Write test for citation export**

Test converting Paper metadata to RIS format. Test converting to BibTeX format.

**Step 2: Implement citation export utility**

Map Paper fields to RIS and BibTeX formats. Return as string.

**Step 3: Implement Zotero service**

Use `pyzotero` to push a Paper as a Zotero item. Map fields: title, authors, DOI, URL, abstract.

**Step 4: Implement API routes**

- `POST /api/papers/{id}/zotero` — Push to user's Zotero
- `GET /api/papers/{id}/export?format=ris|bibtex` — Download citation file

**Step 5: Run tests, commit**

```bash
git commit -m "feat: add Zotero push and RIS/BibTeX citation export"
```

---

## Phase 7: Frontend

### Task 13: React Project Setup

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/Dockerfile`

**Step 1: Scaffold React project**

```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
npm install react-router-dom axios @tanstack/react-query
```

**Step 2: Set up API client**

Create `frontend/src/api/client.ts` — Axios instance with base URL and cookie credentials.

**Step 3: Set up React Query provider and router**

**Step 4: Verify dev server runs**

```bash
npm run dev
# Visit http://localhost:3000
```

**Step 5: Commit**

```bash
git commit -m "feat: scaffold React frontend with Vite, React Query, React Router"
```

---

### Task 14: Auth UI (Login/Logout)

**Files:**
- Create: `frontend/src/pages/LoginPage.tsx`
- Create: `frontend/src/hooks/useAuth.ts`
- Create: `frontend/src/components/ProtectedRoute.tsx`

**Step 1: Implement login page**

Three OAuth buttons (Google, GitHub, ORCID). Each links to `GET /api/auth/login/{provider}`.

**Step 2: Implement useAuth hook**

Calls `GET /api/auth/me` to check auth state. Provides `user`, `isLoading`, `logout`.

**Step 3: Implement ProtectedRoute**

Wrapper that redirects to login if not authenticated.

**Step 4: Commit**

```bash
git commit -m "feat: add login page and auth hooks"
```

---

### Task 15: App Layout & Sidebar

**Files:**
- Create: `frontend/src/components/Layout.tsx`
- Create: `frontend/src/components/Sidebar.tsx`

**Step 1: Implement sidebar**

Sections: "All Feed" link, "My Feeds" list, "Labs" list, "Settings" link. Use React Router NavLink for active state.

**Step 2: Implement layout**

Sidebar + main content area with header (user menu, logout).

**Step 3: Commit**

```bash
git commit -m "feat: add app layout with sidebar navigation"
```

---

### Task 16: Paper Card Component

**Files:**
- Create: `frontend/src/components/PaperCard.tsx`
- Create: `frontend/src/types/paper.ts`

**Step 1: Define Paper TypeScript types**

```typescript
interface Paper {
  id: string;
  title: string;
  authors: { name: string }[] | null;
  abstract: string | null;
  doi: string | null;
  url: string | null;
  published_at: string | null;
  source_type: "rss" | "recommendation" | "pdf_upload";
  source_name: string;
  is_read: boolean;
  is_starred: boolean;
  // Recommendation-specific
  recommended_by?: string;
  recommendation_note?: string;
  // PDF-specific
  pdf_id?: string;
}
```

**Step 2: Implement PaperCard**

Source tag (color-coded), title, authors, time ago, abstract preview (2 lines), action buttons (Open, Zotero dropdown, Star, Read). Recommendation cards show recommender + note. PDF cards show "View PDF" button.

**Step 3: Commit**

```bash
git commit -m "feat: add PaperCard component with source tags and actions"
```

---

### Task 17: All Feed (Timeline) Page

**Files:**
- Create: `frontend/src/pages/AllFeedPage.tsx`
- Create: `frontend/src/hooks/useTimeline.ts`
- Create: `frontend/src/components/FilterBar.tsx`

**Step 1: Implement useTimeline hook**

Uses React Query infinite query to fetch `GET /api/papers/timeline` with cursor-based pagination.

**Step 2: Implement FilterBar**

Filters: source type (RSS/recommendations/PDFs), date range, read/unread, starred. "Mark all read" button.

**Step 3: Implement AllFeedPage**

Renders FilterBar + infinite-scrolling list of PaperCard components. Default landing page.

**Step 4: Commit**

```bash
git commit -m "feat: add All Feed timeline page with infinite scroll and filters"
```

---

### Task 18: Single Feed Page & Feed Management

**Files:**
- Create: `frontend/src/pages/FeedPage.tsx`
- Create: `frontend/src/components/AddFeedModal.tsx`

**Step 1: Implement FeedPage**

Shows papers from a single feed. Same PaperCard list.

**Step 2: Implement AddFeedModal**

Input for RSS URL. On submit, calls `POST /api/feeds`. Shows feed title after detection.

**Step 3: Commit**

```bash
git commit -m "feat: add single feed page and add-feed modal"
```

---

### Task 19: Lab Channel Pages

**Files:**
- Create: `frontend/src/pages/LabPage.tsx`
- Create: `frontend/src/pages/LabSettingsPage.tsx`
- Create: `frontend/src/components/RecommendPaperModal.tsx`

**Step 1: Implement LabPage**

Two tabs: "Feed" (aggregated lab feeds) and "Recommendations" (curated papers + PDFs). Uses same PaperCard.

**Step 2: Implement RecommendPaperModal**

Search for a paper by DOI or from recent reads. Add optional note.

**Step 3: Implement LabSettingsPage**

Manage members (invite link, role changes, remove). Manage lab feeds.

**Step 4: Commit**

```bash
git commit -m "feat: add lab channel pages with feed, recommendations, and settings"
```

---

### Task 20: PDF Viewer & Upload

**Files:**
- Create: `frontend/src/components/PdfViewer.tsx`
- Create: `frontend/src/components/PdfUploadButton.tsx`

**Step 1: Install pdf.js**

```bash
npm install pdfjs-dist
```

**Step 2: Implement PdfViewer**

Modal or full-page viewer using pdf.js. Renders PDF from `/api/labs/{id}/pdfs/{pdf_id}/file`.

**Step 3: Implement PdfUploadButton**

File input, uploads to `POST /api/labs/{id}/pdfs`. Shows progress.

**Step 4: Commit**

```bash
git commit -m "feat: add PDF viewer and upload components"
```

---

### Task 21: Settings Page & Zotero Connection

**Files:**
- Create: `frontend/src/pages/SettingsPage.tsx`

**Step 1: Implement SettingsPage**

Sections: Profile (display name), Zotero (API key + user ID input, test connection button), OAuth (connected providers). Calls `PATCH /api/auth/me`.

**Step 2: Commit**

```bash
git commit -m "feat: add settings page with Zotero connection"
```

---

## Phase 8: Production Deployment

### Task 22: Frontend Build & Nginx Config

**Files:**
- Create: `frontend/Dockerfile` (production multi-stage build)
- Create: `nginx/nginx.conf`
- Create: `docker-compose.prod.yml`

**Step 1: Create production frontend Dockerfile**

Multi-stage: build with Node, serve with Nginx.

**Step 2: Create nginx.conf**

Serve React build, proxy `/api` to FastAPI, SSL config placeholders.

**Step 3: Create docker-compose.prod.yml**

Override dev settings: no volume mounts, production env, nginx service added.

**Step 4: Test production build locally**

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
```

**Step 5: Commit**

```bash
git commit -m "feat: add production Docker build with Nginx reverse proxy"
```

---

### Task 23: SSL & Domain Setup

**Step 1: Configure DNS**

Point domain to Debian server IP.

**Step 2: Add certbot to docker-compose.prod.yml**

Or use Caddy as alternative for automatic SSL.

**Step 3: Update nginx.conf with SSL**

HTTPS redirect, certificate paths.

**Step 4: Test HTTPS access**

**Step 5: Commit**

```bash
git commit -m "feat: add SSL with Let's Encrypt"
```

---

### Task 24: Backup Setup

**Step 1: Create pg_dump backup script**

```bash
#!/bin/bash
docker compose exec postgres pg_dump -U scholar scholarfeed | gzip > backups/scholarfeed-$(date +%Y%m%d).sql.gz
```

**Step 2: Add cron job**

Daily backup at 3 AM.

**Step 3: Commit**

```bash
git commit -m "feat: add PostgreSQL backup script and cron setup"
```
