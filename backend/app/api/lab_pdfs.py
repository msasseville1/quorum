import os
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.config import settings
from app.db import get_db
from app.models.lab import PdfUpload
from app.models.paper import Paper
from app.models.user import User
from app.schemas.pdfs import PdfUploadResponse
from app.services.labs import _verify_membership
from app.tasks.pdf_processor import process_pdf

router = APIRouter(prefix="/api/labs/{lab_id}/pdfs", tags=["lab-pdfs"])


@router.post("", response_model=PdfUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_pdf(
    lab_id: str,
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a PDF to a lab."""
    await _verify_membership(db, lab_id, current_user.id)

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are accepted",
        )

    # Create storage directory
    storage_dir = os.path.join(settings.pdf_storage_path, str(lab_id))
    os.makedirs(storage_dir, exist_ok=True)

    # Save file with a UUID filename
    file_uuid = str(uuid.uuid4())
    file_path = os.path.join(storage_dir, f"{file_uuid}.pdf")
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    # Create PdfUpload record
    pdf_upload = PdfUpload(
        lab_id=lab_id,
        uploaded_by=current_user.id,
        file_path=file_path,
        original_filename=file.filename,
    )
    db.add(pdf_upload)
    await db.commit()
    await db.refresh(pdf_upload)

    # Dispatch Celery task for async processing
    process_pdf.delay(str(pdf_upload.id))

    return PdfUploadResponse(
        id=str(pdf_upload.id),
        original_filename=pdf_upload.original_filename,
        paper_id=None,
        paper_title=None,
        uploaded_by=str(current_user.id),
        uploader_name=current_user.display_name,
        created_at=pdf_upload.created_at,
    )


@router.get("", response_model=list[PdfUploadResponse])
async def list_pdfs(
    lab_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all uploaded PDFs for a lab."""
    await _verify_membership(db, lab_id, current_user.id)

    result = await db.execute(
        select(PdfUpload, User, Paper)
        .join(User, User.id == PdfUpload.uploaded_by)
        .outerjoin(Paper, Paper.id == PdfUpload.paper_id)
        .where(PdfUpload.lab_id == lab_id)
        .order_by(PdfUpload.created_at.desc())
    )

    uploads = []
    for row in result.all():
        upload = row[0]
        uploader = row[1]
        paper = row[2]
        uploads.append(
            PdfUploadResponse(
                id=str(upload.id),
                original_filename=upload.original_filename,
                paper_id=str(paper.id) if paper else None,
                paper_title=paper.title if paper else None,
                uploaded_by=str(uploader.id),
                uploader_name=uploader.display_name,
                created_at=upload.created_at,
            )
        )
    return uploads


@router.get("/{pdf_id}/file")
async def serve_pdf(
    lab_id: str,
    pdf_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Serve a PDF file."""
    await _verify_membership(db, lab_id, current_user.id)

    result = await db.execute(
        select(PdfUpload).where(
            PdfUpload.id == pdf_id,
            PdfUpload.lab_id == lab_id,
        )
    )
    upload = result.scalar_one_or_none()
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF not found",
        )

    if not os.path.isfile(upload.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF file not found on disk",
        )

    return FileResponse(
        path=upload.file_path,
        media_type="application/pdf",
        filename=upload.original_filename,
    )
