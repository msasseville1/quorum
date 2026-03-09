# Feed Catalog & OPML Import/Export — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a browsable journal feed catalog (16 health sciences disciplines, ~100 journals) and OPML import/export to ScholarFeed.

**Architecture:** Static JSON catalog loaded at startup, served via read-only API. OPML parsing/generation with stdlib XML. Frontend: tabbed AddFeedModal with URL input + catalog browser + OPML buttons.

**Tech Stack:** Python (FastAPI, xml.etree.ElementTree, json), React (TanStack Query, Axios), existing project patterns.

---

### Task 1: Clean and Create Catalog JSON

**Files:**
- Create: `backend/data/feed_catalog.json`

**Context:** The raw research data is in `health_sciences_journal_feeds.json` at the project root. It needs to be cleaned into the production schema: each journal gets one `feed_url` (the best working RSS URL) and optional `alternate_feeds`. Journals with only a `journal_page` (no RSS URL) are dropped.

**Step 1: Create the cleaned catalog file**

Transform the raw JSON into the production schema. For each journal:
- Pick the best feed URL: prefer keys in order `current_issue` > `atom_feed` > `most_recent` > `etoc` > `ahead_of_print` > `online_first` > `new_online` > `specialty_feed` > `sciencedirect` > `most_recent` > `recent`.
- Skip journals where no key in `feeds` contains a URL ending in `.xml`, `.rss`, `/rss`, `/atom`, or matching known feed URL patterns (contains `rss`, `feed`, `atom`). Also skip entries where the only key is `journal_page`, `feeds_page`, `alerts_page`, or `podcast`.
- Put remaining feed URLs (excluding page links and podcasts) into `alternate_feeds`.

Output schema:
```json
{
  "categories": [
    {
      "id": "general_medicine",
      "name": "General Medicine",
      "description": "...",
      "journals": [
        {
          "name": "JAMA",
          "publisher": "American Medical Association",
          "feed_url": "https://jamanetwork.com/rss/site_3/67.xml",
          "alternate_feeds": {
            "online_first": "https://jamanetwork.com/rss/site_3/onlineFirst_67.xml"
          }
        }
      ]
    }
  ]
}
```

**Step 2: Verify the file loads**

Run in Python:
```bash
cd backend && python -c "import json; d = json.load(open('data/feed_catalog.json')); cats = d['categories']; print(f'{len(cats)} categories'); print(sum(len(c['journals']) for c in cats), 'journals')"
```

Expected: `16 categories` and a journal count around 80-100 (some dropped).

**Step 3: Commit**

```bash
git add backend/data/feed_catalog.json
git commit -m "feat: add curated health sciences journal feed catalog (16 categories)"
```

---

### Task 2: Catalog Service

**Files:**
- Create: `backend/app/services/catalog.py`

**Step 1: Write the catalog service**

```python
import json
from pathlib import Path

_CATALOG_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "feed_catalog.json"

_catalog: dict | None = None


def _load_catalog() -> dict:
    global _catalog
    if _catalog is None:
        with open(_CATALOG_PATH) as f:
            _catalog = json.load(f)
    return _catalog


def get_categories() -> list[dict]:
    """Return list of categories with journal counts (no journals included)."""
    catalog = _load_catalog()
    return [
        {
            "id": cat["id"],
            "name": cat["name"],
            "description": cat["description"],
            "journal_count": len(cat["journals"]),
        }
        for cat in catalog["categories"]
    ]


def get_category(category_id: str) -> dict | None:
    """Return a single category with its journals, or None if not found."""
    catalog = _load_catalog()
    for cat in catalog["categories"]:
        if cat["id"] == category_id:
            return cat
    return None


def search_journals(query: str) -> list[dict]:
    """Search journals by name (case-insensitive substring). Returns flat list with category info."""
    catalog = _load_catalog()
    q = query.lower()
    results = []
    for cat in catalog["categories"]:
        for journal in cat["journals"]:
            if q in journal["name"].lower() or q in journal.get("publisher", "").lower():
                results.append(
                    {
                        **journal,
                        "category_id": cat["id"],
                        "category_name": cat["name"],
                    }
                )
    return results
```

**Step 2: Verify it works**

```bash
cd backend && python -c "
from app.services.catalog import get_categories, get_category, search_journals
cats = get_categories()
print(f'{len(cats)} categories, first: {cats[0][\"name\"]}')
gm = get_category('general_medicine')
print(f'General Medicine has {len(gm[\"journals\"])} journals')
hits = search_journals('lancet')
print(f'Search \"lancet\": {len(hits)} results')
"
```

Expected: categories load, General Medicine has journals, Lancet search returns multiple hits.

**Step 3: Commit**

```bash
git add backend/app/services/catalog.py
git commit -m "feat: add catalog service for loading and searching journal feeds"
```

---

### Task 3: Catalog API & Schemas

**Files:**
- Create: `backend/app/schemas/catalog.py`
- Create: `backend/app/api/catalog.py`
- Modify: `backend/app/main.py` (add router)

**Step 1: Create catalog schemas**

File: `backend/app/schemas/catalog.py`

```python
from pydantic import BaseModel


class JournalEntry(BaseModel):
    name: str
    publisher: str
    feed_url: str
    alternate_feeds: dict[str, str] | None = None
    category_id: str | None = None
    category_name: str | None = None


class CategorySummary(BaseModel):
    id: str
    name: str
    description: str
    journal_count: int


class CategoryDetail(BaseModel):
    id: str
    name: str
    description: str
    journals: list[JournalEntry]


class CategoryListResponse(BaseModel):
    categories: list[CategorySummary]


class JournalSearchResponse(BaseModel):
    query: str
    results: list[JournalEntry]
```

**Step 2: Create catalog router**

File: `backend/app/api/catalog.py`

```python
from fastapi import APIRouter, HTTPException, Query

from app.schemas.catalog import CategoryDetail, CategoryListResponse, JournalSearchResponse
from app.services.catalog import get_categories, get_category, search_journals

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("/categories", response_model=CategoryListResponse)
async def list_categories():
    """List all journal categories with counts."""
    return CategoryListResponse(categories=get_categories())


@router.get("/categories/{category_id}", response_model=CategoryDetail)
async def get_category_detail(category_id: str):
    """Get all journals in a category."""
    cat = get_category(category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    return cat


@router.get("/search", response_model=JournalSearchResponse)
async def search(q: str = Query(min_length=2)):
    """Search journals by name or publisher."""
    results = search_journals(q)
    return JournalSearchResponse(query=q, results=results)
```

**Step 3: Register the router in main.py**

Add to `backend/app/main.py`:

```python
from app.api.catalog import router as catalog_router
```

And add `app.include_router(catalog_router)` after the existing router registrations.

**Step 4: Test the endpoints**

Start the backend and test with curl:
```bash
curl http://localhost:8000/api/catalog/categories | python -m json.tool | head -20
curl http://localhost:8000/api/catalog/categories/oncology | python -m json.tool | head -30
curl "http://localhost:8000/api/catalog/search?q=lancet" | python -m json.tool | head -30
```

Expected: JSON responses with categories, oncology journals, and Lancet search results.

**Step 5: Commit**

```bash
git add backend/app/schemas/catalog.py backend/app/api/catalog.py backend/app/main.py
git commit -m "feat: add catalog API endpoints (list categories, get category, search)"
```

---

### Task 4: OPML Service

**Files:**
- Create: `backend/app/services/opml.py`

**Step 1: Write the OPML service**

```python
import xml.etree.ElementTree as ET
from datetime import datetime, timezone


def parse_opml(content: bytes) -> list[dict]:
    """Parse OPML file content and return list of feed entries.

    Each entry has: title, xml_url, html_url (optional).
    Searches all <outline> elements recursively for those with xmlUrl attributes.
    """
    root = ET.fromstring(content)
    feeds: list[dict] = []

    for outline in root.iter("outline"):
        xml_url = outline.get("xmlUrl")
        if xml_url:
            feeds.append(
                {
                    "title": outline.get("title") or outline.get("text") or xml_url,
                    "xml_url": xml_url,
                    "html_url": outline.get("htmlUrl"),
                }
            )
    return feeds


def generate_opml(feeds: list[dict]) -> str:
    """Generate OPML 2.0 XML string from a list of feed dicts.

    Each feed dict should have: title, url, description (optional).
    """
    opml = ET.Element("opml", version="2.0")
    head = ET.SubElement(opml, "head")
    ET.SubElement(head, "title").text = "ScholarFeed Subscriptions"
    ET.SubElement(head, "dateCreated").text = datetime.now(timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000"
    )

    body = ET.SubElement(opml, "body")
    for feed in feeds:
        attrs = {
            "text": feed["title"],
            "title": feed["title"],
            "type": "rss",
            "xmlUrl": feed["url"],
        }
        if feed.get("description"):
            attrs["description"] = feed["description"]
        ET.SubElement(body, "outline", **attrs)

    ET.indent(opml)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(
        opml, encoding="unicode"
    )
```

**Step 2: Quick smoke test**

```bash
cd backend && python -c "
from app.services.opml import parse_opml, generate_opml

# Test generate
feeds = [{'title': 'Test', 'url': 'https://example.com/rss', 'description': None}]
xml = generate_opml(feeds)
print('Generated OPML:')
print(xml[:200])

# Test parse round-trip
parsed = parse_opml(xml.encode())
print(f'Parsed {len(parsed)} feeds: {parsed[0][\"title\"]} -> {parsed[0][\"xml_url\"]}')
"
```

Expected: generates valid OPML XML, parses it back to get 1 feed entry.

**Step 3: Commit**

```bash
git add backend/app/services/opml.py
git commit -m "feat: add OPML parse and generate service"
```

---

### Task 5: OPML Import/Export Endpoints

**Files:**
- Modify: `backend/app/api/feeds.py` (add 2 endpoints)

**Step 1: Add OPML endpoints to the feeds router**

Add these imports at the top of `backend/app/api/feeds.py`:

```python
from fastapi import UploadFile, File
from fastapi.responses import Response as RawResponse
from app.services.opml import parse_opml, generate_opml
```

Add these endpoints to the router:

```python
@router.post("/import-opml")
async def import_opml(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Import feeds from an OPML file."""
    content = await file.read()
    try:
        entries = parse_opml(content)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid OPML file")

    imported = 0
    skipped = 0
    failed = 0

    for entry in entries:
        try:
            await subscribe(db, current_user.id, entry["xml_url"])
            imported += 1
        except HTTPException as e:
            if e.status_code == 409:
                skipped += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    return {"imported": imported, "skipped": skipped, "failed": failed, "total": len(entries)}


@router.get("/export-opml")
async def export_opml(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Export user's feed subscriptions as OPML."""
    feeds = await list_user_feeds(db, current_user.id)
    feed_dicts = [
        {"title": f.title, "url": f.url, "description": f.description}
        for f in feeds
    ]
    xml = generate_opml(feed_dicts)
    return RawResponse(
        content=xml,
        media_type="application/xml",
        headers={"Content-Disposition": "attachment; filename=scholarfeed-subscriptions.opml"},
    )
```

**Step 2: Verify endpoints exist**

Restart backend, then:
```bash
curl -s http://localhost:8000/openapi.json | python -c "import sys,json; paths=json.load(sys.stdin)['paths']; print([p for p in paths if 'opml' in p])"
```

Expected: `['/api/feeds/import-opml', '/api/feeds/export-opml']`

**Step 3: Commit**

```bash
git add backend/app/api/feeds.py
git commit -m "feat: add OPML import/export endpoints"
```

---

### Task 6: Enhanced AddFeedModal — Tabbed UI with Catalog Browser

**Files:**
- Modify: `frontend/src/components/AddFeedModal.tsx` (rewrite)
- Modify: `frontend/src/components/AddFeedModal.css` (rewrite)

**Context:** The current `AddFeedModal` is a simple URL input form. Replace it with a tabbed modal:
- **Tab 1 "URL"**: the existing URL input (preserve current behavior).
- **Tab 2 "Browse"**: category chips + journal list with subscribe buttons + search input.
- **Bottom section (both tabs)**: Import OPML / Export OPML buttons.

**Step 1: Rewrite AddFeedModal.tsx**

The new component should:
- Use `useState` for: `activeTab` ("url" | "browse"), `url`, `searchQuery`, `selectedCategory` (null = show all chips, string = show that category's journals).
- Fetch categories on mount: `useQuery` to `GET /api/catalog/categories`.
- Fetch category detail when `selectedCategory` changes: `useQuery` to `GET /api/catalog/categories/{id}`, enabled only when a category is selected.
- Fetch search results when `searchQuery` has 2+ chars: `useQuery` to `GET /api/catalog/search?q=...` with debounce (300ms via setTimeout in useEffect).
- Subscribe mutation: `useMutation` calling `POST /api/feeds` with `{ url: journal.feed_url }`. On success, invalidate `["feeds"]` cache.
- Compare each journal's `feed_url` against the user's existing feeds (passed as prop or fetched) to show checkmark vs. Subscribe button.
- OPML import: hidden `<input type="file" accept=".opml,.xml">` triggered by a button. On file select, POST to `/api/feeds/import-opml` as `multipart/form-data`. Show result summary.
- OPML export: button that fetches `GET /api/feeds/export-opml` and triggers browser download.

Existing feeds are already available via the `["feeds"]` query key used by the Sidebar. Use `useQuery<{ feeds: Feed[] }>({ queryKey: ["feeds"], ... })` to get the user's current feeds and check for overlap.

**Step 2: Rewrite AddFeedModal.css**

Style the modal with:
- Tab bar at the top (two pills/buttons).
- Search input with search icon.
- Category chips: horizontal scrollable row, pill-shaped, active state highlight.
- Journal list: scrollable container (max-height ~400px), each row with name/publisher and action button.
- Subscribe button (primary) vs. subscribed checkmark (muted).
- OPML section: subtle divider, two small buttons side by side.
- Follow existing project styling conventions (check existing `.css` files for color variables, font sizes, etc.).

**Step 3: Test manually**

Open the app, click "+" in the sidebar. Verify:
- Tab switching between URL and Browse works.
- Categories load and display as chips.
- Clicking a category shows its journals.
- Search filters journals across categories.
- Subscribe button calls the API and shows checkmark after success.
- URL tab still works as before.

**Step 4: Commit**

```bash
git add frontend/src/components/AddFeedModal.tsx frontend/src/components/AddFeedModal.css
git commit -m "feat: enhanced AddFeedModal with catalog browser and OPML support"
```

---

### Task 7: Wire Up OPML Buttons

**Files:**
- Modify: `frontend/src/components/AddFeedModal.tsx` (if not fully done in Task 6)

**Step 1: Verify OPML import flow**

The Import OPML button should:
1. Open a file picker (`<input type="file" accept=".opml,.xml">`).
2. On file select, create a `FormData` with the file.
3. POST to `/feeds/import-opml` with `Content-Type: multipart/form-data` (axios handles this when you pass `FormData`).
4. Show a small result banner: "Imported X feeds, skipped Y duplicates".
5. Invalidate `["feeds"]` query cache.

**Step 2: Verify OPML export flow**

The Export OPML button should:
1. Fetch `GET /feeds/export-opml` as a blob.
2. Create a temporary `<a>` element with `URL.createObjectURL(blob)`.
3. Trigger the download with `a.click()`.

This is a common pattern. Use `api.get("/feeds/export-opml", { responseType: "blob" })`.

**Step 3: Test both flows**

- Create an OPML file with 2-3 test feeds and import it.
- Export the subscriptions and verify the downloaded file is valid OPML XML.

**Step 4: Commit**

```bash
git add frontend/src/components/AddFeedModal.tsx
git commit -m "feat: wire up OPML import/export buttons in AddFeedModal"
```

---

### Task 8: Cleanup and Final Verification

**Files:**
- Delete: `health_sciences_journal_feeds.json` (raw research file at project root — no longer needed)

**Step 1: Remove the raw research file**

```bash
rm health_sciences_journal_feeds.json
git add -u
```

**Step 2: Full flow test**

1. Open the app, click "+" to add a feed.
2. Switch to "Browse" tab — categories should load.
3. Click "Oncology" — journals like JAMA Oncology, Lancet Oncology should appear.
4. Subscribe to one journal — it should appear in the sidebar.
5. Go back to Browse — that journal should show a checkmark.
6. Search "lancet" — all Lancet journals across categories should appear.
7. Switch to "URL" tab — paste `https://www.jclinepi.com/current.rss` and subscribe. Should work as before.
8. Click "Export OPML" — file downloads.
9. Unsubscribe from all feeds in Settings.
10. Click "Import OPML" with the exported file — feeds restore.

**Step 3: Commit**

```bash
git commit -m "chore: remove raw research file, finalize catalog feature"
```
