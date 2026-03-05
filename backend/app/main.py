# backend/app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.auth import router as auth_router
from app.api.feeds import router as feeds_router
from app.api.lab_pdfs import router as lab_pdfs_router
from app.api.labs import router as labs_router
from app.api.papers import router as papers_router
from app.api.zotero import router as zotero_router
from app.api.catalog import router as catalog_router
from app.api.social import router as social_router
from app.config import settings

app = FastAPI(title="Quorum", version="0.1.0")

app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(feeds_router)
app.include_router(lab_pdfs_router)
app.include_router(labs_router)
app.include_router(papers_router)
app.include_router(zotero_router)
app.include_router(catalog_router)
app.include_router(social_router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
