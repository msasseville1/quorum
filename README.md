# Quorum

Self-hosted academic paper reader for research teams. Aggregates RSS feeds from journals and preprint servers, supports lab collaboration, and integrates with Zotero.

## Features

**Feed Aggregation**
- Subscribe to RSS/Atom feeds from any publisher or preprint server
- Auto-discovery of feed URLs from journal homepages
- Smart deduplication by DOI (global) and URL (per-feed)
- Configurable polling intervals per feed
- OPML import/export for bulk subscription management
- Built-in journal catalog for browsing and subscribing

**Paper Management**
- Unified timeline mixing RSS feeds, lab recommendations, and uploaded PDFs
- Reading list for saving papers to read later
- Read / dismiss / star states per paper
- Cursor-based infinite scroll
- Reading streak tracking
- "New since last visit" divider
- Bulk dismiss for clearing backlogs

**Open Access & Full Text**
- Automatic open access detection via Unpaywall API
- Direct PDF links for arXiv and SAGE journals
- EZproxy prefix support for institutional proxy access
- OpenURL resolver integration for library link resolvers
- Google Scholar fallback for finding full text

**Lab Collaboration**
- Create research labs with admin/member roles
- Shared feed subscriptions visible to all lab members
- Recommend papers to labmates with notes
- Social proof signals: see what your lab is reading and saving
- Invite-based lab joining with time-limited tokens
- Upload and share PDFs within a lab

**Zotero Integration**
- Push paper citations directly to your Zotero library
- Export citations as BibTeX or RIS

**Authentication**
- Email/password registration and login
- OAuth via Google, GitHub, and ORCID

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, TypeScript, React Router 7, React Query 5, Vite 7 |
| Backend | FastAPI, SQLAlchemy 2 (async), Pydantic 2 |
| Database | PostgreSQL 16 |
| Cache & Queue | Redis 7, Celery 5 |
| PDF Processing | PyMuPDF |
| Auth | JWT (python-jose), bcrypt, authlib (OAuth) |
| Feeds | feedparser, httpx |
| Deployment | Docker Compose, Nginx |

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Git

### Development

```bash
# Clone the repository
git clone https://github.com/msasseville1/quorum.git
cd quorum

# Copy environment config
cp .env.example .env

# Start all services
docker compose up --build

# Run database migrations
docker compose exec api alembic upgrade head

# Build the frontend
cd frontend && npm install && npx vite build && cd ..
```

The app is available at `http://localhost:8000`.

### Production

```bash
# Configure environment
cp .env.example .env
# Edit .env with production values (SECRET_KEY, OAuth credentials, etc.)

# Build and start
docker compose -f docker-compose.prod.yml up --build -d

# Run migrations
docker compose -f docker-compose.prod.yml exec api alembic upgrade head
```

Nginx serves the frontend and proxies API requests. Configure SSL with the included script:

```bash
./scripts/setup-ssl.sh
```

## Configuration

Create a `.env` file from the example:

```
DATABASE_URL=postgresql+asyncpg://scholar:scholar@postgres:5432/scholarfeed
REDIS_URL=redis://redis:6379/0
SECRET_KEY=change-me-in-production
BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:3000
PDF_STORAGE_PATH=/app/storage/pdfs

# OAuth (optional — fill in for social login)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
ORCID_CLIENT_ID=
ORCID_CLIENT_SECRET=
```

## Architecture

```
quorum/
  backend/
    app/
      api/          # FastAPI route handlers
      models/       # SQLAlchemy models
      schemas/      # Pydantic request/response schemas
      services/     # Business logic
      tasks/        # Celery async tasks (feed polling, PDF processing)
      utils/        # Feed parser, citation export, feed discovery
    alembic/        # Database migrations
  frontend/
    src/
      pages/        # React page components
      components/   # Reusable UI components
      hooks/        # Custom React hooks
      api/          # API client
      types/        # TypeScript type definitions
  nginx/            # Production reverse proxy config
  scripts/          # Backup, restore, SSL setup
  storage/          # PDF file storage (gitignored)
```

### Services

| Service | Role |
|---------|------|
| `api` | FastAPI application server |
| `worker` | Celery worker for async tasks (PDF processing, metadata lookup) |
| `beat` | Celery Beat scheduler (feed polling on configurable intervals) |
| `postgres` | Primary database |
| `redis` | Task queue broker and cache |
| `nginx` | Reverse proxy and static file server (production) |

## Backups

Daily database backups with 30-day retention:

```bash
# Manual backup
./scripts/backup.sh

# Restore from backup
./scripts/restore.sh backups/scholarfeed-20260309_030000.sql.gz
```

Automate with cron:

```
0 3 * * * /path/to/quorum/scripts/backup.sh
```

## License

MIT
