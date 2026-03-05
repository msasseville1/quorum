# Quorum Rebrand Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Rename the app from Lector/ScholarFeed to Quorum, update the visual identity (colors, logo, favicon), and implement psychological engagement patterns (positive framing, "new since last visit", social proof).

**Architecture:** Pure frontend renaming + CSS variable updates for branding. Backend string replacements for API title, User-Agent, and OPML exports. Social proof requires a new lightweight API endpoint querying existing `UserPaperState` data for lab co-members. "New since last visit" requires a `last_visited_at` column on the User model.

**Tech Stack:** React 19, CSS custom properties, FastAPI, SQLAlchemy 2.0 async, PostgreSQL, Alembic

---

### Task 1: Rename — Frontend

**Files:**
- Modify: `frontend/index.html` (lines 5, 7, 19)
- Modify: `frontend/src/components/Sidebar.tsx` (lines 40-41)
- Modify: `frontend/src/pages/LoginPage.tsx` (lines 78-80, 92)
- Modify: `frontend/src/hooks/useTheme.ts` (line 14)
- Modify: `frontend/src/components/AddFeedModal.tsx` (line 146)

**Step 1: Update index.html**

Change title and localStorage key:

```html
<!-- line 7 -->
<title>Quorum</title>

<!-- line 19: change localStorage key -->
localStorage.getItem("quorum-theme")
```

Note: The favicon (`/vite.svg` on line 5) will be replaced in Task 4.

**Step 2: Update Sidebar.tsx**

```tsx
// line 40-41
<span className="sidebar-brand-icon">Q</span>
<h2 className="sidebar-brand-name">Quorum</h2>
```

**Step 3: Update LoginPage.tsx**

```tsx
// line 78
<div className="login-brand-icon">Q</div>
// line 79
<h1 className="login-brand-title">Quorum</h1>
// line 80
<p className="login-brand-tagline">Collective Research Intelligence</p>
// line 92
"Join your lab on Quorum"
```

**Step 4: Update useTheme.ts**

```typescript
// line 14
const STORAGE_KEY = "quorum-theme";
```

**Step 5: Update AddFeedModal.tsx**

```typescript
// line 146
a.download = "quorum-subscriptions.opml";
```

**Step 6: Build to verify**

Run: `cd frontend && npx vite build`
Expected: Clean build, 0 errors

**Step 7: Commit**

```bash
git add frontend/
git commit -m "feat: rename Lector to Quorum across frontend"
```

---

### Task 2: Rename — Backend

**Files:**
- Modify: `backend/app/main.py` (line 15)
- Modify: `backend/app/services/feeds.py` (line 60)
- Modify: `backend/app/api/feeds.py` (line 105)
- Modify: `backend/app/services/opml.py` (line 34)
- Modify: `backend/app/utils/pdf_extractor.py` (lines 34, 63)
- Modify: `backend/app/tasks/celery_app.py` (line 4)
- Modify: `backend/pyproject.toml` (line 2)
- Modify: `README.md` (line 1)

**Step 1: Update main.py**

```python
# line 15
app = FastAPI(title="Quorum", version="0.1.0")
```

**Step 2: Update feeds.py User-Agent**

```python
# line 60
"User-Agent": "Quorum/1.0 (Research Feed Reader; +https://github.com/quorum)",
```

**Step 3: Update feeds API OPML export filename**

```python
# line 105 in backend/app/api/feeds.py
headers={"Content-Disposition": "attachment; filename=quorum-subscriptions.opml"}
```

**Step 4: Update opml.py OPML title**

```python
# line 34
ET.SubElement(head, "title").text = "Quorum Subscriptions"
```

**Step 5: Update pdf_extractor.py User-Agent**

```python
# lines 34 and 63
headers={"User-Agent": "Quorum/1.0"}
```

**Step 6: Update celery_app.py**

```python
# line 4
celery_app = Celery("quorum", broker=settings.redis_url)
```

**Step 7: Update pyproject.toml**

```toml
# line 2
name = "quorum"
```

**Step 8: Update README.md**

```markdown
# Quorum
```

**Step 9: Verify backend syntax**

Run: `cd backend && python3 -c "import ast; [ast.parse(open(f).read()) for f in ['app/main.py', 'app/services/feeds.py', 'app/api/feeds.py', 'app/services/opml.py', 'app/tasks/celery_app.py']]"`
Expected: No errors

**Step 10: Commit**

```bash
git add backend/ README.md
git commit -m "feat: rename ScholarFeed/Lector to Quorum across backend"
```

---

### Task 3: Color Palette Update

**Files:**
- Modify: `frontend/src/index.css` (light theme root variables + dark theme overrides)

**Step 1: Update light theme primary colors**

Replace in the `:root` block:

```css
/* Old */
--color-primary: #e85d04;
--color-primary-hover: #d45303;
--color-primary-subtle: rgba(232, 93, 4, 0.08);
--color-primary-text: #c44d03;

/* New — deeper burnt orange */
--color-primary: #c2410c;
--color-primary-hover: #9a3412;
--color-primary-subtle: rgba(194, 65, 12, 0.08);
--color-primary-text: #9a3412;
```

**Step 2: Add teal accent variables to light theme**

Add after the primary color block in `:root`:

```css
/* Accent — teal for labs/collaboration */
--color-accent: #0d9488;
--color-accent-hover: #0f766e;
--color-accent-subtle: rgba(13, 148, 136, 0.08);
--color-accent-text: #0f766e;
```

**Step 3: Update dark theme primary colors**

Replace in the `[data-theme="dark"]` block:

```css
/* Old */
--color-primary: #f97316;
--color-primary-hover: #fb923c;
--color-primary-subtle: rgba(249, 115, 22, 0.12);
--color-primary-text: #f97316;

/* New */
--color-primary: #ea580c;
--color-primary-hover: #f97316;
--color-primary-subtle: rgba(234, 88, 12, 0.12);
--color-primary-text: #ea580c;
```

**Step 4: Add teal accent to dark theme**

```css
--color-accent: #14b8a6;
--color-accent-hover: #2dd4bf;
--color-accent-subtle: rgba(20, 184, 166, 0.12);
--color-accent-text: #14b8a6;
```

**Step 5: Warm up background slightly**

In `:root`, change:

```css
--color-background: #f8f6f2;
```

**Step 6: Update sidebar active/hover to use primary (confirm it references the variable, not hardcoded)**

Verify that `--sidebar-active-bg` and `--sidebar-active-text` reference `--color-primary-subtle` and `--color-primary` respectively. These should auto-update with the new primary.

**Step 7: Build to verify**

Run: `cd frontend && npx vite build`
Expected: Clean build

**Step 8: Commit**

```bash
git add frontend/src/index.css
git commit -m "feat: update color palette — deeper orange primary, teal accent"
```

---

### Task 4: Logo SVG & Favicon

**Files:**
- Create: `frontend/public/quorum.svg` (new favicon)
- Modify: `frontend/index.html` (line 5 — favicon reference)
- Modify: `frontend/src/components/Sidebar.css` (sidebar brand icon adjustments)

**Step 1: Create the Q mark SVG favicon**

Create `frontend/public/quorum.svg` — a geometric Q with three converging dots forming the tail:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <!-- Circle forming the Q body -->
  <circle cx="28" cy="28" r="22" stroke="#c2410c" stroke-width="6" fill="none"/>
  <!-- Q tail — diagonal stroke -->
  <line x1="40" y1="40" x2="56" y2="56" stroke="#c2410c" stroke-width="6" stroke-linecap="round"/>
  <!-- Three converging dots (quorum sensing) -->
  <circle cx="58" cy="50" r="3" fill="#c2410c"/>
  <circle cx="50" cy="58" r="3" fill="#c2410c"/>
  <circle cx="56" cy="56" r="3.5" fill="#c2410c"/>
</svg>
```

Note: This is a starting point — refine the SVG geometry for visual balance. The key elements are: open Q letterform + three dots converging at the tail.

**Step 2: Update favicon reference in index.html**

```html
<!-- line 5 -->
<link rel="icon" type="image/svg+xml" href="/quorum.svg" />
```

**Step 3: Adjust sidebar brand icon for Q**

The existing `.sidebar-brand-icon` CSS works for "Q" as it did for "L" — both are single characters. The serif italic Q from Newsreader is visually distinctive. No CSS changes needed unless the Q looks cramped, in which case adjust font-size from 19px to 18px.

**Step 4: Delete old vite.svg if it exists**

```bash
rm -f frontend/public/vite.svg
```

**Step 5: Build to verify**

Run: `cd frontend && npx vite build`
Expected: Clean build, quorum.svg included in dist

**Step 6: Commit**

```bash
git add frontend/public/ frontend/index.html
git commit -m "feat: add Quorum Q-mark favicon, remove Vite default"
```

---

### Task 5: Login Page Rebrand

**Files:**
- Modify: `frontend/src/pages/LoginPage.css` (gradient colors)

**Step 1: Update brand panel gradient to use new primary**

Find the gradient on the brand panel (`.login-brand-panel` or similar) and update:

```css
/* Old gradient: #e85d04 → #dc580d → #c44d03 */
/* New gradient: deeper, richer */
background: linear-gradient(135deg, #c2410c 0%, #9a3412 50%, #7c2d12 100%);
```

**Step 2: Update decorative elements if they reference old orange**

Check for any hardcoded orange in the login page CSS (e.g., decorative shapes, borders). Update to use `var(--color-primary)` or the new hex values.

**Step 3: Build and visually verify**

Run: `cd frontend && npx vite build`
Expected: Clean build

**Step 4: Commit**

```bash
git add frontend/src/pages/LoginPage.css
git commit -m "feat: update login page gradient for Quorum brand"
```

---

### Task 6: Positive Unread Framing

**Files:**
- Modify: `frontend/src/pages/AllFeedPage.tsx` (unread count display, subtitle text)

**Step 1: Change subtitle from "X unread of Y papers" to positive framing**

Find the subtitle display (currently shows `"${unreadCount} unread of ${items.length} papers"`) and replace:

```tsx
// Compute "new today" count — papers published in the last 24 hours that are unread
const newTodayCount = useMemo(() => {
  const oneDayAgo = new Date(Date.now() - 24 * 60 * 60 * 1000);
  return items.filter(
    (p) => !p.is_read && p.published_at && new Date(p.published_at) > oneDayAgo
  ).length;
}, [items]);

// Subtitle text
const subtitle = newTodayCount > 0
  ? `${newTodayCount} new today`
  : unreadCount > 0
    ? `${unreadCount} to read`
    : null;
```

**Step 2: Update the unread chip label**

If the toolbar shows `Unread(${unreadCount})`, keep it — that's functional UI, not emotional framing. The positive framing is for the page subtitle/hero area only.

**Step 3: Build to verify**

Run: `cd frontend && npx vite build`
Expected: Clean build

**Step 4: Commit**

```bash
git add frontend/src/pages/AllFeedPage.tsx
git commit -m "feat: positive unread framing — show 'new today' count"
```

---

### Task 7: "New Since Last Visit" Divider

**Files:**
- Create: `backend/alembic/versions/b5e2a9c31f7d_add_last_visited_at_to_users.py`
- Modify: `backend/app/models/user.py` (add last_visited_at column)
- Modify: `backend/app/api/papers.py` (return last_visited_at in timeline response)
- Modify: `backend/app/services/papers.py` (update last_visited_at on timeline fetch)
- Modify: `frontend/src/hooks/useTimeline.ts` (expose last_visited_at)
- Modify: `frontend/src/pages/AllFeedPage.tsx` (render divider)
- Modify: `frontend/src/pages/AllFeedPage.css` (divider styling)

**Step 1: Add last_visited_at to User model**

In `backend/app/models/user.py`, add:

```python
last_visited_at: Mapped[datetime | None] = mapped_column(
    DateTime(timezone=True), nullable=True
)
```

**Step 2: Create Alembic migration**

Create `backend/alembic/versions/b5e2a9c31f7d_add_last_visited_at_to_users.py`:

```python
"""Add last_visited_at to users table."""
from typing import Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b5e2a9c31f7d'
down_revision: Union[str, None] = 'a3f1c8d92b4e'
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column('users', sa.Column('last_visited_at', sa.DateTime(timezone=True), nullable=True))

def downgrade() -> None:
    op.drop_column('users', 'last_visited_at')
```

**Step 3: Apply migration via Docker**

```bash
docker exec sasseville-rss-postgres-1 psql -U scholar scholarfeed -c \
  "ALTER TABLE users ADD COLUMN last_visited_at TIMESTAMPTZ;"
docker exec sasseville-rss-postgres-1 psql -U scholar scholarfeed -c \
  "UPDATE alembic_version SET version_num = 'b5e2a9c31f7d';"
```

**Step 4: Update timeline API to return and update last_visited_at**

In `backend/app/api/papers.py`, in the timeline endpoint:

```python
# At the start of the endpoint, capture the user's last_visited_at
previous_visit = current_user.last_visited_at

# At the end, before returning, update last_visited_at (only on first page)
if cursor is None:  # first page load = new visit
    current_user.last_visited_at = datetime.now(timezone.utc)
    await db.commit()

# Include previous_visit in response metadata
```

Add `last_visited_at` as an ISO string in the timeline response (add to the response dict).

**Step 5: Update frontend useTimeline to expose last_visited_at**

In `frontend/src/hooks/useTimeline.ts`, extract `last_visited_at` from the first page response and expose it.

**Step 6: Render the "New since" divider in AllFeedPage**

In `frontend/src/pages/AllFeedPage.tsx`:

```tsx
// Between paper cards, insert a divider when crossing the last_visited_at boundary
{lastVisitedAt && !p.is_read && p.published_at &&
 new Date(p.published_at) > new Date(lastVisitedAt) &&
 /* previous paper was before lastVisitedAt or this is the first */ && (
  <div className="new-since-divider">
    <span>New since your last visit</span>
  </div>
)}
```

**Step 7: Style the divider**

In `frontend/src/pages/AllFeedPage.css`:

```css
.new-since-divider {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  margin: 4px 0;
}

.new-since-divider::before,
.new-since-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--color-primary-subtle);
}

.new-since-divider span {
  font-size: 12px;
  font-weight: 500;
  color: var(--color-primary);
  white-space: nowrap;
}
```

**Step 8: Build and verify**

Run: `cd frontend && npx vite build`
Expected: Clean build

**Step 9: Commit**

```bash
git add backend/ frontend/
git commit -m "feat: add 'new since last visit' divider with visit tracking"
```

---

### Task 8: Social Proof on Paper Cards

**Files:**
- Create: `backend/app/api/social.py` (new lightweight endpoint)
- Modify: `backend/app/main.py` (register router)
- Modify: `frontend/src/pages/AllFeedPage.tsx` (fetch and display lab signals)
- Modify: `frontend/src/components/PaperCard.tsx` (render social proof line)
- Modify: `frontend/src/components/PaperCard.css` (social proof styling)

**Step 1: Create social proof API endpoint**

Create `backend/app/api/social.py`:

```python
"""Social proof endpoint — lab member interactions on papers."""

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.lab import LabMembership
from app.models.paper import UserPaperState
from app.models.user import User

router = APIRouter(prefix="/social", tags=["social"])


@router.get("/lab-signals")
async def get_lab_signals(
    paper_ids: str,  # comma-separated UUIDs
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return lab member interaction counts for a set of papers.

    Response: { "paper_id": { "read_count": N, "starred_by": ["Name", ...] } }
    """
    ids = [pid.strip() for pid in paper_ids.split(",") if pid.strip()]
    if not ids:
        return {}

    # Find all lab co-members (users in same labs as current user)
    my_labs = select(LabMembership.lab_id).where(
        LabMembership.user_id == current_user.id
    )
    co_member_ids = (
        select(LabMembership.user_id)
        .where(
            LabMembership.lab_id.in_(my_labs),
            LabMembership.user_id != current_user.id,
        )
        .distinct()
    )

    # Query read counts
    read_result = await db.execute(
        select(
            UserPaperState.paper_id,
            func.count(UserPaperState.user_id).label("read_count"),
        )
        .where(
            UserPaperState.paper_id.in_(ids),
            UserPaperState.user_id.in_(co_member_ids),
            UserPaperState.is_read == True,  # noqa: E712
        )
        .group_by(UserPaperState.paper_id)
    )

    # Query starred-by names
    starred_result = await db.execute(
        select(UserPaperState.paper_id, User.display_name)
        .join(User, User.id == UserPaperState.user_id)
        .where(
            UserPaperState.paper_id.in_(ids),
            UserPaperState.user_id.in_(co_member_ids),
            UserPaperState.is_starred == True,  # noqa: E712
        )
    )

    signals = {}
    for row in read_result.all():
        pid = str(row.paper_id)
        signals.setdefault(pid, {"read_count": 0, "starred_by": []})
        signals[pid]["read_count"] = row.read_count

    for row in starred_result.all():
        pid = str(row.paper_id)
        signals.setdefault(pid, {"read_count": 0, "starred_by": []})
        signals[pid]["starred_by"].append(row.display_name)

    return signals
```

**Step 2: Register the router in main.py**

```python
from app.api.social import router as social_router
app.include_router(social_router, prefix="/api")
```

**Step 3: Fetch lab signals in AllFeedPage**

In `frontend/src/pages/AllFeedPage.tsx`, add a `useQuery` that fetches lab signals for the visible paper IDs:

```typescript
const visiblePaperIds = interleavedItems.slice(0, 30).map(p => p.id).join(",");

const { data: labSignals } = useQuery({
  queryKey: ["lab-signals", visiblePaperIds],
  queryFn: () =>
    api.get("/social/lab-signals", { params: { paper_ids: visiblePaperIds } })
      .then(r => r.data),
  enabled: !!visiblePaperIds,
  staleTime: 60_000,
});
```

Pass `labSignals` data to PaperCard as a prop.

**Step 4: Render social proof in PaperCard**

In `frontend/src/components/PaperCard.tsx`, add below the source tag line:

```tsx
{labSignal && (labSignal.read_count > 0 || labSignal.starred_by.length > 0) && (
  <div className="paper-social-proof">
    {labSignal.starred_by.length > 0
      ? `Starred by ${labSignal.starred_by.join(", ")}`
      : `${labSignal.read_count} in your lab read this`}
  </div>
)}
```

**Step 5: Style social proof**

In `frontend/src/components/PaperCard.css`:

```css
.paper-social-proof {
  font-size: 11px;
  font-weight: 500;
  color: var(--color-accent, var(--color-primary));
  padding: 2px 0;
  display: flex;
  align-items: center;
  gap: 4px;
}
```

Uses `--color-accent` (the teal from Task 3) to visually distinguish lab signals from personal interactions.

**Step 6: Build and verify**

Run: `cd frontend && npx vite build`
Expected: Clean build

**Step 7: Commit**

```bash
git add backend/ frontend/
git commit -m "feat: add social proof — show lab member interactions on papers"
```
