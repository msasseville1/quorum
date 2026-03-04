import re

import httpx
import pymupdf  # PyMuPDF


DOI_PATTERN = re.compile(r"(10\.\d{4,}/[^\s,;}\]]+)")


def extract_text_from_pdf(file_path: str, max_pages: int = 3) -> str:
    """Extract text from first N pages of a PDF."""
    doc = pymupdf.open(file_path)
    text = ""
    for page_num in range(min(max_pages, len(doc))):
        text += doc[page_num].get_text()
    doc.close()
    return text


def extract_doi_from_text(text: str) -> str | None:
    """Find DOI in extracted text."""
    match = DOI_PATTERN.search(text)
    if match:
        doi = match.group(1).rstrip(".,;")
        return doi
    return None


async def fetch_crossref_metadata(doi: str) -> dict | None:
    """Fetch paper metadata from CrossRef API by DOI (async version)."""
    url = f"https://api.crossref.org/works/{doi}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers={"User-Agent": "ScholarFeed/0.1"})
            if response.status_code != 200:
                return None
            data = response.json()["message"]
            authors = []
            for a in data.get("author", []):
                name_parts = []
                if a.get("given"):
                    name_parts.append(a["given"])
                if a.get("family"):
                    name_parts.append(a["family"])
                authors.append({"name": " ".join(name_parts)})
            return {
                "title": data.get("title", [""])[0],
                "authors": authors,
                "abstract": data.get("abstract", ""),
                "doi": doi,
                "url": data.get("URL", ""),
                "published_at": None,  # Could parse date-parts
            }
    except Exception:
        return None


def fetch_crossref_metadata_sync(doi: str) -> dict | None:
    """Fetch paper metadata from CrossRef API by DOI (sync version for Celery tasks)."""
    url = f"https://api.crossref.org/works/{doi}"
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.get(url, headers={"User-Agent": "ScholarFeed/0.1"})
            if response.status_code != 200:
                return None
            data = response.json()["message"]
            authors = []
            for a in data.get("author", []):
                name_parts = []
                if a.get("given"):
                    name_parts.append(a["given"])
                if a.get("family"):
                    name_parts.append(a["family"])
                authors.append({"name": " ".join(name_parts)})
            return {
                "title": data.get("title", [""])[0],
                "authors": authors,
                "abstract": data.get("abstract", ""),
                "doi": doi,
                "url": data.get("URL", ""),
            }
    except Exception:
        return None
