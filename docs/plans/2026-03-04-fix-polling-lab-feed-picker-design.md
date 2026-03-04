# Fix Feed Polling & Lab Feed Picker — Design

**Date:** 2026-03-04
**Status:** Approved

## Problem

Two issues reported:

1. **Feed polling is broken.** Celery beat dispatches `poll_all_feeds` every 15 minutes, but the worker discards it with `KeyError: 'app.tasks.feed_poller.poll_all_feeds'` — "Received unregistered task." No papers are fetched.

2. **Adding feeds to a lab is tedious.** The current UI forces users to type a raw URL to add a feed to a lab. Users want to pick from feeds they already subscribe to.

## Root Cause Analysis

### Polling failure

`celery_app.autodiscover_tasks(["app.tasks"])` searches each listed package for a file literally named `tasks.py`. The actual task lives in `feed_poller.py`, so autodiscover never finds it. The task name is registered in the beat schedule but never loaded into the worker's task registry.

**Evidence:** Running `celery_app.tasks.keys()` inside the worker container returns only built-in Celery tasks. Manually importing `app.tasks.feed_poller` registers the task successfully.

## Design

### Part 1 — Fix Celery task registration

Add explicit imports to `backend/app/tasks/__init__.py`:

```python
from app.tasks.celery_app import celery_app
import app.tasks.feed_poller    # register polling tasks
import app.tasks.pdf_processor  # register PDF tasks

__all__ = ["celery_app"]
```

After changing the file, rebuild the worker and beat containers so they pick up the new import.

### Part 2 — Lab feed picker

Replace the URL text input in the Lab Manage panel's Feeds section with a dropdown of the user's existing feeds.

**Behaviour:**
- Dropdown lists all feeds the user subscribes to
- Feeds already added to the lab are excluded from the list
- Selecting a feed and clicking "Add" calls the existing `POST /api/labs/{id}/feeds` endpoint with the feed's ID
- If the user has no unlinked feeds, show a disabled placeholder: "All your feeds are already added"

**Components changed:** `LabPage.tsx` only (Manage panel Feeds section, ~lines 241-280). No backend changes needed — the existing endpoint already accepts a feed ID.
