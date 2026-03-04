# ScholarFeed — Research RSS Reader Design

**Date:** 2026-03-04
**Status:** Approved

## Overview

ScholarFeed is a self-hosted RSS reader built for researchers. It aggregates academic paper feeds into a unified timeline, supports lab-level collaboration with shared feeds and manual paper recommendations, integrates with Zotero for citation management, and allows PDF uploads with metadata extraction.

## Tech Stack

- **Backend:** Python, FastAPI, Celery, SQLAlchemy
- **Frontend:** React + TypeScript
- **Database:** PostgreSQL 16
- **Cache/Broker:** Redis 7
- **Deployment:** Docker Compose on Debian server
- **Auth:** OAuth (Google, GitHub, ORCID) via authlib

## Architecture

```
Nginx (reverse proxy, SSL, static files)
├── React SPA (port 3000)
├── FastAPI Backend (port 8000)
├── Celery Workers (feed polling, PDF processing, Zotero sync)
├── PostgreSQL (relational data)
├── Redis (Celery broker, caching)
└── File Store (uploaded PDFs)
```

Single FastAPI monolith serving the REST API. Celery handles all background work. Nginx sits in front for SSL termination and serving the React build. All containerized via Docker Compose.

## Data Model

### User
- id, email, display_name, oauth_provider, oauth_id, zotero_api_key, created_at

### Lab
- id, name, description, created_by (FK User), created_at

### LabMembership
- user_id (FK), lab_id (FK), role (admin/member), joined_at

### Feed
- id, url, title, description, last_polled_at, poll_interval, feed_type (rss/atom)
- Shared across users — same RSS URL = one Feed record, polled once

### UserSubscription
- user_id (FK), feed_id (FK), created_at

### LabSubscription
- lab_id (FK), feed_id (FK), added_by (FK User)

### Paper
- id, feed_id (FK), title, authors (JSONB), abstract, doi, url, published_at, raw_metadata (JSONB), created_at

### UserPaperState
- user_id (FK), paper_id (FK), is_read, is_starred, read_at

### LabRecommendation
- id, lab_id (FK), paper_id (FK), recommended_by (FK User), note, created_at

### PdfUpload
- id, lab_id (FK), uploaded_by (FK User), file_path, paper_id (FK), original_filename, created_at

## API Design

### Auth (`/api/auth`)
- `GET /auth/login/{provider}` — Initiate OAuth flow
- `GET /auth/callback/{provider}` — OAuth callback, returns JWT
- `GET /auth/me` — Current user profile
- `PATCH /auth/me` — Update profile (display name, Zotero API key)

### Feeds (`/api/feeds`)
- `GET /feeds` — List user's subscribed feeds
- `POST /feeds` — Subscribe to a feed by URL
- `DELETE /feeds/{id}` — Unsubscribe
- `GET /feeds/{id}/papers` — Papers in a feed (paginated)

### Papers (`/api/papers`)
- `GET /papers` — All papers across subscriptions (paginated, filterable)
- `GET /papers/timeline` — Unified mixed feed (RSS + recommendations + PDFs, cursor-based)
- `GET /papers/{id}` — Paper detail
- `PATCH /papers/{id}/state` — Mark read/unread, star/unstar
- `POST /papers/{id}/zotero` — Push citation to Zotero
- `GET /papers/{id}/export` — Download as RIS or BibTeX

### Labs (`/api/labs`)
- `POST /labs` — Create a lab
- `GET /labs` — List user's labs
- `GET /labs/{id}` — Lab detail
- `POST /labs/{id}/members` — Invite member (generates invite link)
- `DELETE /labs/{id}/members/{user_id}` — Remove member
- `PATCH /labs/{id}/members/{user_id}` — Change role

### Lab Feeds (`/api/labs/{id}/feeds`)
- `GET /labs/{id}/feeds` — List lab feeds
- `POST /labs/{id}/feeds` — Add feed to lab
- `DELETE /labs/{id}/feeds/{feed_id}` — Remove feed

### Lab Recommendations (`/api/labs/{id}/recommendations`)
- `GET /labs/{id}/recommendations` — List recommendations
- `POST /labs/{id}/recommendations` — Recommend a paper
- `DELETE /labs/{id}/recommendations/{rec_id}` — Remove recommendation

### Lab PDFs (`/api/labs/{id}/pdfs`)
- `POST /labs/{id}/pdfs` — Upload PDF
- `GET /labs/{id}/pdfs` — List uploaded PDFs
- `GET /labs/{id}/pdfs/{id}/file` — Serve PDF file

## Frontend Structure

### Layout
Sidebar navigation + main content area.

### All Feed (Default Landing View)
Unified chronological timeline mixing all sources:
- RSS papers from personal subscriptions
- RSS papers from lab channel feeds
- Lab recommendations (with recommender name and note)
- Uploaded PDFs (with "View PDF" action)

Each card shows a source tag (color-coded by type), paper metadata, abstract preview, and action buttons.

### Pages
- **All Feed** — Mixed timeline, default view
- **Single Feed** — Papers from one feed
- **Lab Channel** — Two tabs: "Feed" (aggregated lab feeds) and "Recommendations"
- **Lab PDF Viewer** — In-app pdf.js viewer for uploaded PDFs
- **Settings** — Manage subscriptions, Zotero API key, OAuth accounts

### Paper Card Actions
- **Open** — Opens paper URL in new browser tab
- **View PDF** — Opens in-app pdf.js viewer (for uploaded PDFs)
- **Zotero** — Push citation via API, dropdown for BibTeX/RIS export
- **Star** — Bookmark
- **Mark read/unread**

### Interactions
- Infinite scroll or pagination
- Filter bar: source type, lab, date range, read/unread, starred
- "Add feed" modal: paste RSS URL, auto-detects title
- Lab invite: generates shareable link
- Mark all read (scoped to current filter)

## Background Jobs

### Celery Beat (Scheduled)
- **Feed poller** — Every 15 min (configurable per feed). Fetches RSS/Atom, parses new entries, deduplicates by DOI/URL, creates Paper records.
- **Stale feed detector** — Daily. Flags feeds with 7+ consecutive days of errors.

### Celery Workers (On-demand)
- **PDF processor** — On upload: extracts text (pymupdf/pdfplumber), extracts DOI, fetches metadata from CrossRef/OpenAlex, links or creates Paper record.
- **Zotero push** — Uses pyzotero to push citations. Maps paper metadata to Zotero item fields.

### Error Handling
- Feed polling: 3 retries with exponential backoff
- PDF extraction: logs failures, creates paper with partial metadata
- Zotero push: user-facing error toast with retry option

### Redis Usage
- Celery broker and result backend
- Feed content cache (10 min TTL)
- Rate limiting for external APIs (CrossRef, Zotero)

## Auth & User Management

### OAuth Flow
1. User clicks sign-in provider button
2. Frontend redirects to `/api/auth/login/{provider}`
3. FastAPI redirects to provider OAuth consent screen
4. Callback creates/matches User, issues JWT (httpOnly cookie)

Libraries: authlib (OAuth), python-jose (JWT)

### Roles
- **User** — manages own feeds, joins labs
- **Lab Admin** — creates lab, manages members and lab feeds
- **Lab Member** — views lab feeds, recommends papers, uploads PDFs

### Lab Invites
- Admin generates invite link (`/join/{token}`, 7-day expiry)
- Clicking while logged in adds user as member
- Admin can promote/remove members

### Zotero Connection
- User enters Zotero API key + user ID in Settings
- Stored encrypted in database
- Validated on save via test API call

### Sessions
- JWT: 7-day expiry, refresh token: 30 days
- Logout invalidates refresh token

## Deployment

### Docker Compose Services
- nginx — Reverse proxy, SSL (Let's Encrypt/certbot), serves React build
- api — FastAPI (uvicorn)
- worker — Celery worker
- beat — Celery Beat scheduler
- postgres — PostgreSQL 16
- redis — Redis 7

### Directory Structure
```
scholar-feed/
├── docker-compose.yml
├── docker-compose.prod.yml
├── nginx/nginx.conf
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic/
│   └── app/ (main, config, models, schemas, api, services, tasks, utils)
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   └── src/ (components, pages, hooks, api, stores, types)
├── storage/              # PDF volume mount
└── docs/plans/
```

### SSL & Web Access
- Nginx with Let's Encrypt via certbot
- Domain pointed to Debian server
- All traffic HTTPS

### Backups
- PostgreSQL: pg_dump cron job
- PDF storage: volume backup

### Environment
- .env file for secrets (JWT secret, OAuth client IDs, DB password)
- docker-compose.prod.yml for production overrides
