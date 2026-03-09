# Feed Catalog & OPML Import/Export — Design

## Overview

Add a built-in journal feed catalog and OPML import/export to ScholarFeed. Users can browse ~100 health sciences journals organized by 16 disciplines and subscribe with one click, instead of hunting for RSS URLs. OPML support lets users bulk-import feeds from other readers and export their subscriptions for sharing or backup.

## Approach

Static JSON catalog bundled with the backend. Loaded once at startup, served via lightweight API endpoints. No database changes needed — subscribing from the catalog reuses the existing `POST /api/feeds` flow.

## Backend

### Catalog Data

File: `backend/data/feed_catalog.json`

Simplified schema per journal:

```json
{
  "categories": [
    {
      "id": "general_medicine",
      "name": "General Medicine",
      "description": "Broad-scope medical journals covering all areas of clinical medicine",
      "journals": [
        {
          "name": "JAMA",
          "publisher": "American Medical Association",
          "feed_url": "https://jamanetwork.com/rss/site_3/67.xml",
          "alternate_feeds": {
            "online_first": "https://jamanetwork.com/rss/site_3/onlineFirst_67.xml",
            "most_read": "https://jamanetwork.com/rss/site_3/mostReadArticles.xml"
          }
        }
      ]
    }
  ]
}
```

Rules for the catalog:
- Only journals with a working RSS/Atom URL are included (no journal-page-only entries).
- Each journal has one `feed_url` (primary). Preference: `current_issue` > `most_recent` > `online_first` > `specialty_feed`.
- Optional `alternate_feeds` object for power users.

16 categories: General Medicine, Surgery, Epidemiology/Public Health, Pharmacology/Toxicology, Oncology, Cardiology, Neurology/Neuroscience, Pediatrics, Psychiatry/Psychology, Emergency Medicine, Infectious Disease, Radiology/Imaging, Rehabilitation/Physical Therapy, Respiratory/Pulmonology, Immunology/Allergy, Gastroenterology/Hepatology.

### Catalog Service

File: `backend/app/services/catalog.py`

- Loads `feed_catalog.json` once at module import.
- `get_categories()` — returns list of `{id, name, description, journal_count}`.
- `get_category(category_id)` — returns full category with journals.
- `search_journals(query)` — case-insensitive substring match on journal name across all categories. Returns flat list of matching journals with their category info.

### Catalog API

File: `backend/app/api/catalog.py`

Router prefix: `/api/catalog`

| Method | Path | Description |
|--------|------|-------------|
| GET | `/categories` | List all categories with journal counts |
| GET | `/categories/{category_id}` | Get journals in a category |
| GET | `/search?q=...` | Search journals by name |

No authentication required — catalog is public read-only data.

### OPML Service

File: `backend/app/services/opml.py`

- `parse_opml(file_content: bytes) -> list[dict]` — Parses OPML XML, extracts `<outline>` elements with `xmlUrl` attributes. Returns list of `{title, xml_url, html_url?}`.
- `generate_opml(feeds: list[Feed]) -> str` — Generates OPML XML string from a list of Feed ORM objects. Standard OPML 2.0 format with `<outline>` elements.

Uses `xml.etree.ElementTree` — no new dependencies.

### OPML Endpoints

Added to existing `backend/app/api/feeds.py`:

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/feeds/import-opml` | Upload OPML file, subscribe to all feeds |
| GET | `/api/feeds/export-opml` | Download user's subscriptions as OPML |

Import flow: parse OPML -> for each feed URL, call existing `subscribe()` (skips duplicates) -> return summary `{imported: N, skipped: N, failed: N}`.

Export flow: query user's feeds -> generate OPML -> return as `application/xml` with `Content-Disposition: attachment`.

## Frontend

### Enhanced AddFeedModal

The existing `AddFeedModal` becomes a tabbed modal with two tabs:

**"URL" tab** — unchanged, the existing URL text input + Subscribe button.

**"Browse" tab:**
- Search input at the top (filters journals by name across all categories).
- Category chips/pills below the search (horizontally scrollable row).
- Clicking a category shows its journals as a scrollable list.
- Each journal row: journal name, publisher (smaller text), Subscribe button.
- Already-subscribed journals show a checkmark instead of Subscribe.

**OPML section** at the bottom of the modal (visible on both tabs):
- "Import OPML" button — opens file picker, uploads to `POST /api/feeds/import-opml`.
- "Export OPML" button — triggers download from `GET /api/feeds/export-opml`.

### Component Changes

- `AddFeedModal.tsx` — reworked with tab state, catalog fetch, search, category selection, subscribe actions.
- `AddFeedModal.css` — new styles for tabs, category chips, journal list, OPML buttons.

### Data Flow

1. Modal opens -> fetches `GET /api/catalog/categories` to show category chips.
2. User clicks a category -> fetches `GET /api/catalog/categories/{id}` to show journals.
3. User types in search -> fetches `GET /api/catalog/search?q=...` (debounced).
4. User clicks Subscribe on a journal -> calls existing `POST /api/feeds` with `{url: journal.feed_url}`.
5. On success, invalidates `["feeds"]` query cache so sidebar updates.

## No Database Changes

The catalog is static JSON. Subscribing from the catalog uses the same `Feed` + `UserSubscription` tables and `subscribe()` service as manual URL entry. No migrations needed.

## No New Dependencies

- Catalog: plain JSON, loaded with `json.load()`.
- OPML: `xml.etree.ElementTree` (stdlib).
- Frontend: existing React Query + Axios.
