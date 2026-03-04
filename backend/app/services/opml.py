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
