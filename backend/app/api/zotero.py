"""API routes for Zotero push and citation export."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db import get_db
from app.models.user import User
from app.services.papers import get_paper
from app.services.zotero import push_to_zotero
from app.utils.citation_export import paper_to_bibtex, paper_to_ris

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/papers", tags=["zotero"])


@router.post("/{paper_id}/zotero")
async def push_paper_to_zotero(
    paper_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Push a paper citation to the user's Zotero library."""
    paper = await get_paper(db, paper_id)

    try:
        result = await push_to_zotero(current_user, paper)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.error("Zotero API error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Zotero API error: {exc}",
        )

    return result


@router.get("/{paper_id}/export")
async def export_paper_citation(
    paper_id: str,
    format: str = Query(default="ris", description="Citation format: ris or bibtex"),
    db: AsyncSession = Depends(get_db),
):
    """Download a paper citation as RIS or BibTeX file."""
    paper = await get_paper(db, paper_id)

    # Build a filename stem from doi or paper id
    filename_stem = paper.doi.replace("/", "_") if paper.doi else str(paper.id)

    if format == "bibtex":
        content = paper_to_bibtex(paper)
        media_type = "application/x-bibtex"
        filename = f"{filename_stem}.bib"
    else:
        content = paper_to_ris(paper)
        media_type = "application/x-research-info-systems"
        filename = f"{filename_stem}.ris"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
