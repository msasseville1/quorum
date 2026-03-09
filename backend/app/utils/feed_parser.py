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

        # Extract categories/tags (arXiv primary_category, subject tags, etc.)
        categories: list[str] = []
        if hasattr(entry, "arxiv_primary_category"):
            primary = entry.arxiv_primary_category.get("term", "")
            if primary:
                categories.append(primary)
        if hasattr(entry, "tags"):
            for tag in entry.tags:
                term = tag.get("term", "")
                if term and term not in categories:
                    categories.append(term)

        # Detect PDF URL from feed links (arXiv provides direct PDF links)
        pdf_url = None
        for link in entry.get("links", []):
            href = link.get("href", "")
            link_type = link.get("type", "")
            link_title = link.get("title", "")
            if link_type == "application/pdf" or link_title == "pdf" or href.endswith(".pdf"):
                pdf_url = href
                break

        # For arXiv, construct PDF URL from abs URL if not found in links
        entry_link = entry.get("link", "")
        if not pdf_url and "arxiv.org/abs/" in entry_link:
            pdf_url = entry_link.replace("/abs/", "/pdf/") + ".pdf"

        # For SAGE journals, construct PDF URL from abstract URL
        # SAGE Digital Health and other Gold OA journals have freely accessible PDFs
        # but DOIs may not be registered with Crossref yet (Unpaywall returns 404)
        if not pdf_url and "sagepub.com/doi/abs/" in entry_link:
            clean_url = entry_link.split("?")[0]  # Strip tracking params
            pdf_url = clean_url.replace("/doi/abs/", "/doi/pdf/")

        # Clean URL: strip tracking params from SAGE URLs
        clean_entry_link = entry_link
        if "sagepub.com/" in entry_link and "?" in entry_link:
            clean_entry_link = entry_link.split("?")[0]

        papers.append(
            {
                "title": entry.get("title", "Untitled"),
                "authors": authors,
                "abstract": _clean_html(entry.get("summary", "")),
                "doi": doi,
                "url": clean_entry_link or entry.get("link", ""),
                "published_at": published_at,
                "raw_metadata": {
                    "id": entry.get("id", ""),
                    "links": [link.get("href", "") for link in entry.get("links", [])],
                    "categories": categories if categories else None,
                    "pdf_url": pdf_url,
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
