# Fix Feed Polling & Lab Feed Picker — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Fix broken Celery feed polling (task not registered) and replace the manual URL input in lab feed management with a dropdown picker of the user's existing feeds.

**Architecture:** One-line backend fix for task registration, then a schema+service change to support feed-ID-based lab feed addition, and a frontend change to swap the URL input for a `<select>` dropdown.

**Tech Stack:** Python (Celery, FastAPI, SQLAlchemy async), React (TanStack Query), existing project patterns.

---

### Task 1: Fix Celery Task Registration

**Files:**
- Modify: `backend/app/tasks/__init__.py`

**Step 1: Edit `__init__.py` to import task modules explicitly**

Replace the entire file contents with:

```python
from app.tasks.celery_app import celery_app
import app.tasks.feed_poller  # noqa: F401 – register polling tasks
import app.tasks.pdf_processor  # noqa: F401 – register PDF tasks

__all__ = ["celery_app"]
```

The `import app.tasks.feed_poller` statement causes Python to execute `feed_poller.py`, which runs the `@celery_app.task(...)` decorator and registers `poll_all_feeds` in the worker's task registry.

**Step 2: Rebuild and restart Docker containers**

Run:
```bash
docker compose up -d --build worker beat
```

Expected: containers rebuild and restart cleanly.

**Step 3: Verify task is now registered**

Run:
```bash
docker exec sasseville-rss-worker-1 python3 -c "from app.tasks.celery_app import celery_app; print([k for k in celery_app.tasks.keys() if 'poll' in k])"
```

Expected output: `['app.tasks.feed_poller.poll_all_feeds']`

**Step 4: Commit**

```bash
git add backend/app/tasks/__init__.py
git commit -m "fix: register Celery task modules via explicit imports"
```

---

### Task 2: Backend — Add feed_id to LabFeedAdd Schema and Service

**Files:**
- Modify: `backend/app/schemas/labs.py`
- Modify: `backend/app/services/labs.py`
- Modify: `backend/app/api/labs.py`

**Goal:** Accept `feed_id` (UUID) instead of `url` (string) when adding a feed to a lab. The frontend will send the ID of an existing feed from the user's subscriptions. Keep the URL path as a fallback.

**Step 1: Update `LabFeedAdd` schema**

In `backend/app/schemas/labs.py`, change `LabFeedAdd` from:

```python
class LabFeedAdd(BaseModel):
    url: str
```

To:

```python
class LabFeedAdd(BaseModel):
    feed_id: UUID | None = None
    url: str | None = None
```

This allows the frontend to send either `feed_id` (preferred, for the picker) or `url` (fallback, for manual entry).

**Step 2: Update `add_lab_feed` service signature and logic**

In `backend/app/services/labs.py`, change the `add_lab_feed` function signature from:

```python
async def add_lab_feed(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    url: str,
) -> Feed:
```

To:

```python
async def add_lab_feed(
    db: AsyncSession,
    lab_id: uuid.UUID,
    user_id: uuid.UUID,
    url: str | None = None,
    feed_id: uuid.UUID | None = None,
) -> Feed:
```

Then at the top of the function body, AFTER the `_verify_admin` call, add a new branch for `feed_id`:

```python
    await _verify_admin(db, lab_id, user_id)

    if feed_id:
        # Look up the feed directly by ID
        result = await db.execute(select(Feed).where(Feed.id == feed_id))
        feed = result.scalar_one_or_none()
        if not feed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Feed not found",
            )
        # Check if lab is already subscribed
        sub_result = await db.execute(
            select(LabSubscription).where(
                LabSubscription.lab_id == lab_id,
                LabSubscription.feed_id == feed.id,
            )
        )
        if sub_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Lab is already subscribed to this feed",
            )
        # Create lab subscription
        subscription = LabSubscription(
            lab_id=lab_id, feed_id=feed.id, added_by=user_id
        )
        db.add(subscription)
        await db.commit()
        await db.refresh(feed)
        return feed

    if not url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either feed_id or url must be provided",
        )

    # ... rest of existing URL-based logic continues unchanged ...
```

**Step 3: Update the API endpoint call site**

In `backend/app/api/labs.py`, change the `add_lab_feed_endpoint` function from:

```python
    feed = await add_lab_feed(db, lab_id, current_user.id, body.url)
```

To:

```python
    feed = await add_lab_feed(db, lab_id, current_user.id, url=body.url, feed_id=body.feed_id)
```

**Step 4: Commit**

```bash
git add backend/app/schemas/labs.py backend/app/services/labs.py backend/app/api/labs.py
git commit -m "feat: support feed_id in lab feed addition alongside url"
```

---

### Task 3: Frontend — Replace URL Input with Feed Picker Dropdown

**Files:**
- Modify: `frontend/src/pages/LabPage.tsx`
- Modify: `frontend/src/pages/LabPage.css`

**Goal:** In the Manage panel's Feeds section, replace the URL text input with a `<select>` dropdown of the user's existing feeds. Feeds already added to the lab are excluded from the dropdown.

**Step 1: Add Feed type import**

At the top of `LabPage.tsx`, the `Feed` type is already imported from `../types`. Verify this line exists:

```tsx
import type { Lab, Paper } from "../types";
```

Change it to:

```tsx
import type { Feed, Lab, Paper } from "../types";
```

**Step 2: Add user feeds query**

After the `labFeedsData` query (around line 92), add a new query to fetch the user's personal feeds:

```tsx
  // Fetch user's personal feeds (for the picker)
  const { data: userFeedsData } = useQuery<{ feeds: Feed[] }>({
    queryKey: ["feeds"],
    queryFn: async () => {
      const res = await api.get("/feeds");
      return res.data;
    },
  });
```

**Step 3: Compute available feeds**

After line `const labFeeds = labFeedsData?.feeds ?? [];` (around line 117), add:

```tsx
  const userFeeds = userFeedsData?.feeds ?? [];
  // Feeds the user subscribes to that are NOT already in this lab
  const labFeedIds = new Set(labFeeds.map((f) => f.id));
  const availableFeeds = userFeeds.filter((f) => !labFeedIds.has(f.id));
```

**Step 4: Replace newFeedUrl state with selectedFeedId state**

Change:
```tsx
  const [newFeedUrl, setNewFeedUrl] = useState("");
```

To:
```tsx
  const [selectedFeedId, setSelectedFeedId] = useState("");
```

**Step 5: Update addFeedMutation to send feed_id**

Change:
```tsx
  const addFeedMutation = useMutation({
    mutationFn: () => api.post(`/labs/${labId}/feeds`, { url: newFeedUrl.trim() }),
    onSuccess: () => {
      setNewFeedUrl("");
      void queryClient.invalidateQueries({ queryKey: ["lab-feeds", labId] });
    },
  });
```

To:
```tsx
  const addFeedMutation = useMutation({
    mutationFn: () => api.post(`/labs/${labId}/feeds`, { feed_id: selectedFeedId }),
    onSuccess: () => {
      setSelectedFeedId("");
      void queryClient.invalidateQueries({ queryKey: ["lab-feeds", labId] });
    },
  });
```

**Step 6: Replace the URL input JSX with a select dropdown**

Replace the entire `<div className="lab-add-feed-row">` block (lines 356-371):

```tsx
            <div className="lab-add-feed-row">
              <input
                className="lab-add-feed-input"
                type="url"
                placeholder="https://example.com/feed.xml"
                value={newFeedUrl}
                onChange={(e) => setNewFeedUrl(e.target.value)}
              />
              <button
                className="lab-add-feed-btn"
                onClick={() => addFeedMutation.mutate()}
                disabled={addFeedMutation.isPending || !newFeedUrl.trim()}
              >
                {addFeedMutation.isPending ? "Adding..." : "Add Feed"}
              </button>
            </div>
```

With:

```tsx
            <div className="lab-add-feed-row">
              <select
                className="lab-add-feed-select"
                value={selectedFeedId}
                onChange={(e) => setSelectedFeedId(e.target.value)}
                disabled={availableFeeds.length === 0}
              >
                <option value="">
                  {availableFeeds.length === 0
                    ? "All your feeds are already added"
                    : "Select a feed to add…"}
                </option>
                {availableFeeds.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.title}
                  </option>
                ))}
              </select>
              <button
                className="lab-add-feed-btn"
                onClick={() => addFeedMutation.mutate()}
                disabled={addFeedMutation.isPending || !selectedFeedId}
              >
                {addFeedMutation.isPending ? "Adding..." : "Add"}
              </button>
            </div>
```

**Step 7: Add select styles to LabPage.css**

In `frontend/src/pages/LabPage.css`, replace the `.lab-add-feed-input` rule block (lines 370-384):

```css
.lab-add-feed-input {
  flex: 1;
  padding: 6px 10px;
  font-size: 13px;
  font-family: var(--font-family);
  border: 1px solid var(--color-border);
  border-radius: 6px;
  outline: none;
  transition: border-color 0.15s ease;
}

.lab-add-feed-input:focus {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}
```

With:

```css
.lab-add-feed-select {
  flex: 1;
  padding: 6px 10px;
  font-size: 13px;
  font-family: var(--font-family);
  border: 1px solid var(--color-border);
  border-radius: 6px;
  outline: none;
  background: var(--color-surface);
  cursor: pointer;
  transition: border-color 0.15s ease;
}

.lab-add-feed-select:focus {
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

.lab-add-feed-select:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
```

**Step 8: Commit**

```bash
git add frontend/src/pages/LabPage.tsx frontend/src/pages/LabPage.css
git commit -m "feat: replace lab feed URL input with feed picker dropdown"
```

---

### Verification

After all tasks, verify end-to-end:

1. **Feed polling:** Check worker logs (`docker compose logs worker --tail 50`) — should no longer show `KeyError`. Wait for the next beat cycle (or trigger manually with `docker exec sasseville-rss-worker-1 python3 -c "from app.tasks.feed_poller import poll_all_feeds; poll_all_feeds.delay()"`) and confirm papers appear in the database.

2. **Lab feed picker:** Navigate to a lab → click Manage → Feeds section → verify dropdown shows user's feeds excluding any already added → select one → click "Add" → feed appears in the list and is removed from dropdown → verify "All your feeds are already added" shows when all feeds are linked.
