from fastapi import APIRouter, HTTPException, Query

from app.schemas.catalog import CategoryDetail, CategoryListResponse, JournalSearchResponse
from app.services.catalog import get_categories, get_category, search_journals

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("/categories", response_model=CategoryListResponse)
async def list_categories():
    """List all journal categories with counts."""
    return CategoryListResponse(categories=get_categories())


@router.get("/categories/{category_id}", response_model=CategoryDetail)
async def get_category_detail(category_id: str):
    """Get all journals in a category."""
    cat = get_category(category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    return cat


@router.get("/search", response_model=JournalSearchResponse)
async def search(q: str = Query(min_length=2)):
    """Search journals by name or publisher."""
    results = search_journals(q)
    return JournalSearchResponse(query=q, results=results)
