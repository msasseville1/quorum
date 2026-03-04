import re
from datetime import datetime, timezone
from time import mktime

import feedparser


DOI_PATTERN = re.compile(r"(10\.\d{4,}/[^\s]+)")


def parse_feed_entries(content: str | bytes) -> list[dict]:
    """Parse RSS/Atom feed content and return list of paper-like dicts."""
    parsed = feedparser.parse(content)
    papers = []
    for entry in parsed.entries:
        # Extract DOI from various locations
        doi = _extract_doi(entry)

        # Parse published date
        published_at = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published_at = datetime.fromtimestamp(
                mktime(entry.published_parsed), tz=timezone.utc
            )
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            published_at = datetime.fromtimestamp(
                mktime(entry.updated_parsed), tz=timezone.utc
            )

        # Extract authors
        authors = None
        if hasattr(entry, "authors"):
            authors = [{"name": a.get("name", "")} for a in entry.authors]
        elif hasattr(entry, "author"):
            authors = [{"name": entry.author}]

        papers.append(
            {
                "title": entry.get("title", "Untitled"),
                "authors": authors,
                "abstract": _clean_html(entry.get("summary", "")),
                "doi": doi,
                "url": entry.get("link", ""),
                "published_at": published_at,
                "raw_metadata": {
                    "id": entry.get("id", ""),
                    "links": [link.get("href", "") for link in entry.get("links", [])],
                },
            }
        )
    return papers


def _extract_doi(entry) -> str | None:
    """Try to extract DOI from entry metadata or links."""
    # Check dc:identifier or prism:doi
    for key in ("dc_identifier", "prism_doi", "doi"):
        val = entry.get(key, "")
        if val:
            match = DOI_PATTERN.search(val)
            if match:
                return match.group(1).rstrip(".")

    # Check links for DOI URLs
    for link in entry.get("links", []):
        href = link.get("href", "")
        if "doi.org" in href:
            match = DOI_PATTERN.search(href)
            if match:
                return match.group(1).rstrip(".")

    # Check entry ID
    entry_id = entry.get("id", "")
    if "doi.org" in entry_id:
        match = DOI_PATTERN.search(entry_id)
        if match:
            return match.group(1).rstrip(".")

    return None


def _clean_html(text: str) -> str:
    """Remove HTML tags from text."""
    return re.sub(r"<[^>]+>", "", text).strip()
