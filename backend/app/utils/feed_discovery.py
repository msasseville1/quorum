"""RSS/Atom feed autodiscovery from HTML pages.

When a user submits a journal homepage URL instead of a direct feed URL,
this module discovers the actual RSS/Atom feed by:

0. Recognising known preprint server URLs (arXiv, bioRxiv, medRxiv)
1. Parsing HTML <link rel="alternate"> tags (the RSS autodiscovery standard)
2. Detecting publisher-specific patterns (Springer Nature, etc.)
3. Trying common feed URL patterns as a fallback
"""

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse


class _FeedLinkParser(HTMLParser):
    """Extract RSS/Atom feed links from HTML <link> tags."""

    def __init__(self) -> None:
        super().__init__()
        self.feed_urls: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "link":
            return
        attr_dict = {k.lower(): (v or "") for k, v in attrs}
        rel = attr_dict.get("rel", "")
        type_ = attr_dict.get("type", "")
        href = attr_dict.get("href", "")

        if "alternate" in rel.lower() and href and type_ in (
            "application/rss+xml",
            "application/atom+xml",
            "application/feed+json",
        ):
            self.feed_urls.append({
                "url": href,
                "title": attr_dict.get("title", ""),
                "type": type_,
            })


def discover_feed_urls(html_content: str, base_url: str) -> list[str]:
    """Parse HTML for RSS autodiscovery link tags.

    Returns a list of absolute feed URLs found via <link rel="alternate">.
    """
    parser = _FeedLinkParser()
    try:
        parser.feed(html_content)
    except Exception:
        return []

    # Resolve relative URLs and deduplicate
    seen: set[str] = set()
    urls: list[str] = []
    for entry in parser.feed_urls:
        absolute = urljoin(base_url, entry["url"])
        if absolute not in seen:
            seen.add(absolute)
            urls.append(absolute)
    return urls


# ---------------------------------------------------------------------------
# Publisher-specific feed discovery
# ---------------------------------------------------------------------------

_SPRINGER_DOMAINS = {
    "link.springer.com",
    "springeropen.com",
    "biomedcentral.com",
    "springermedicine.com",
    "www.springermedicine.com",
    "www.springeropen.com",
}

_SPRINGER_JOURNAL_ID_RE = re.compile(r"/journal/(\d+)")


def discover_publisher_feeds(html_content: str, page_url: str) -> list[str]:
    """Detect publisher-specific feed URLs from page content and URL.

    Handles publishers that don't use standard RSS autodiscovery tags.
    Currently supports:
    - Springer Nature / BMC / SpringerOpen journals
    """
    parsed_url = urlparse(page_url)
    domain = parsed_url.netloc.lower()

    urls: list[str] = []

    # Springer Nature family — extract journal ID and build RSS URL
    is_springer = any(domain.endswith(d) for d in _SPRINGER_DOMAINS)
    if is_springer:
        # Find journal IDs in URLs within the page
        journal_ids = set(_SPRINGER_JOURNAL_ID_RE.findall(html_content))
        # Also check the page URL itself
        url_match = _SPRINGER_JOURNAL_ID_RE.search(page_url)
        if url_match:
            journal_ids.add(url_match.group(1))

        for jid in journal_ids:
            rss_url = (
                f"https://link.springer.com/search.rss"
                f"?facet-content-type=Article&facet-journal-id={jid}"
            )
            urls.append(rss_url)

    return urls


def guess_feed_urls(page_url: str) -> list[str]:
    """Generate common feed URL patterns from a page URL.

    Tries paths like /feed, /rss, /rss.xml etc. as a heuristic fallback
    when autodiscovery tags aren't found in the HTML.
    """
    parsed = urlparse(page_url)
    base = f"{parsed.scheme}://{parsed.netloc}"

    common_paths = [
        "/feed",
        "/feed/",
        "/rss",
        "/rss.xml",
        "/atom.xml",
        "/feed.xml",
        "/index.xml",
    ]
    return [base + path for path in common_paths]


# ---------------------------------------------------------------------------
# Preprint server URL normalisation (arXiv, bioRxiv, medRxiv)
# ---------------------------------------------------------------------------

# arXiv list page: /list/cs.AI/recent, /list/cs.AI/2024, /list/cs.AI/new
_ARXIV_LIST_RE = re.compile(r"/list/([a-zA-Z\-]+(?:\.[a-zA-Z\-]+)?)")
# arXiv search or category page: /search/?query=cs.AI, etc.
_ARXIV_CATEGORY_RE = re.compile(r"^[a-z]{2,}(?:\.[A-Z][A-Za-z]+)?$")


def normalise_preprint_url(url: str) -> str | None:
    """Convert known preprint server URLs to their RSS feed URL.

    Returns the RSS feed URL if a mapping is found, or None if the URL
    is not recognised as a preprint server URL.

    Supported patterns:
    - arXiv list pages:  arxiv.org/list/cs.AI/recent  →  rss.arxiv.org/rss/cs.AI
    - arXiv search pages: arxiv.org/search/?...        →  None (can't map)
    - bioRxiv collections: biorxiv.org/collection/...  →  connect.biorxiv.org/...
    """
    parsed = urlparse(url)
    domain = parsed.netloc.lower().lstrip("www.")

    # ---- arXiv ----
    if "arxiv.org" in domain:
        # Pattern 1: /list/cs.AI/recent or /list/cs.AI/2024
        match = _ARXIV_LIST_RE.search(parsed.path)
        if match:
            category = match.group(1)
            return f"https://rss.arxiv.org/rss/{category}"

        # Pattern 2: user pasted the RSS URL directly on wrong domain
        # e.g. https://arxiv.org/rss/cs.AI
        if parsed.path.startswith("/rss/"):
            category = parsed.path[5:].strip("/")
            if category:
                return f"https://rss.arxiv.org/rss/{category}"

    # ---- rss.arxiv.org already ----
    if domain == "rss.arxiv.org":
        # Already the correct feed domain — return as-is
        return url

    return None


def looks_like_html(content: str) -> bool:
    """Quick heuristic to check if response content is HTML, not a feed."""
    trimmed = content.strip()[:500].lower()
    return "<html" in trimmed or "<!doctype html" in trimmed
