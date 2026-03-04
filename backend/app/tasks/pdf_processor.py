from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.lab import PdfUpload
from app.models.paper import Paper
from app.tasks.celery_app import celery_app
from app.utils.pdf_extractor import (
    extract_doi_from_text,
    extract_text_from_pdf,
    fetch_crossref_metadata_sync,
)

# Sync database URL for Celery tasks
sync_db_url = settings.database_url.replace("+asyncpg", "+psycopg2")


@celery_app.task(name="app.tasks.pdf_processor.process_pdf")
def process_pdf(pdf_upload_id: str):
    """Extract metadata from uploaded PDF and link to Paper record."""
    engine = create_engine(sync_db_url)
    with Session(engine) as db:
        upload = db.execute(
            select(PdfUpload).where(PdfUpload.id == pdf_upload_id)
        ).scalar_one_or_none()
        if not upload:
            return

        # Extract text and find DOI
        text = extract_text_from_pdf(upload.file_path)
        doi = extract_doi_from_text(text)

        if doi:
            # Check if paper already exists
            paper = db.execute(
                select(Paper).where(Paper.doi == doi)
            ).scalar_one_or_none()

            if not paper:
                # Fetch metadata from CrossRef
                metadata = fetch_crossref_metadata_sync(doi)
                if metadata:
                    paper = Paper(
                        title=metadata["title"],
                        authors=metadata["authors"],
                        abstract=metadata.get("abstract"),
                        doi=doi,
                        url=metadata.get("url"),
                    )
                else:
                    # Create paper with just the DOI
                    paper = Paper(title=f"Paper (DOI: {doi})", doi=doi)
                db.add(paper)
                db.flush()

            upload.paper_id = paper.id
        else:
            # No DOI found -- create paper from filename
            title = upload.original_filename.replace(".pdf", "").replace("_", " ")
            paper = Paper(title=title)
            db.add(paper)
            db.flush()
            upload.paper_id = paper.id

        db.commit()
    engine.dispose()
