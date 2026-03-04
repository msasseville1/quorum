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
