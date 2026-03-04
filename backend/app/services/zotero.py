"""Zotero push service using pyzotero."""

from pyzotero import zotero


async def push_to_zotero(user, paper) -> dict:
    """Push a paper citation to user's Zotero library.

    Requires user.zotero_api_key and user.zotero_user_id to be configured.
    Uses pyzotero (synchronous) to create a journalArticle item in the user's
    Zotero library.
    """
    if not user.zotero_api_key or not user.zotero_user_id:
        raise ValueError("Zotero API key and user ID are required. Configure in Settings.")

    zot = zotero.Zotero(user.zotero_user_id, "user", user.zotero_api_key)

    # Create Zotero item from template
    template = zot.item_template("journalArticle")
    template["title"] = paper.title
    if paper.authors:
        template["creators"] = [
            {
                "creatorType": "author",
                "firstName": (
                    a.get("name", "").split()[0] if " " in a.get("name", "") else ""
                ),
                "lastName": a.get("name", "").split()[-1],
            }
            for a in paper.authors
        ]
    if paper.abstract:
        template["abstractNote"] = paper.abstract
    if paper.doi:
        template["DOI"] = paper.doi
    if paper.url:
        template["url"] = paper.url
    if paper.published_at:
        template["date"] = paper.published_at.strftime("%Y-%m-%d")

    # pyzotero is synchronous, so we call it directly.
    # In production, this would be dispatched as a Celery task.
    result = zot.create_items([template])
    return {
        "status": "success",
        "zotero_key": result.get("successful", {}).get("0", {}).get("key", ""),
    }
