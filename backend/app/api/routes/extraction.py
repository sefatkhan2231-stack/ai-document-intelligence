
from pathlib import Path
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_db
from app.models.document import Document

from app.services.document_extractor import (
    extract_document
)

router = APIRouter(
    prefix="/api/v1/extraction",
    tags=["Document Extraction"]
)


@router.post("/{document_id}/process")
def process_document(
    document_id: str,
    db: Session = Depends(get_db)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    if document.status == "processing":
        raise HTTPException(
            status_code=409,
            detail="Document is already processing"
        )

    file_path = (
        Path(settings.UPLOAD_DIR)
        / document.stored_filename
    )

    if not file_path.exists():
        document.status = "failed"
        document.error_message = "Stored file not found"
        db.commit()

        raise HTTPException(
            status_code=404,
            detail="Stored document file not found"
        )

    try:

        document.status = "processing"
        document.error_message = None
        db.commit()

        result = extract_document(str(file_path))

        document.extracted_text = result["text"]

        document.page_count = result.get(
            "total_pages",
            result.get("row_count", 0)
        )

        document.extraction_method = result[
            "extraction_method"
        ]

        document.extracted_at = datetime.now(
            timezone.utc
        )

        document.status = "processed"
        document.error_message = None

        db.commit()

        return {
            "success": True,
            "document_id": document.id,
            "filename": document.original_filename,
            "document_type": result["document_type"],
            "extraction_method": result["extraction_method"],
            "page_count": document.page_count,
            "text_length": len(result["text"]),
            "extracted_text": result["text"]
        }

    except Exception as exc:

        db.rollback()

        document = db.query(Document).filter(
            Document.id == document_id
        ).first()

        if document:
            document.status = "failed"
            document.error_message = str(exc)
            db.commit()

        raise HTTPException(
            status_code=500,
            detail=f"Document extraction failed: {exc}"
        )


@router.get("/{document_id}/text")
def get_extracted_text(
    document_id: str,
    db: Session = Depends(get_db)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    if document.status != "processed":
        raise HTTPException(
            status_code=409,
            detail="Document has not been processed"
        )

    return {
        "document_id": document.id,
        "filename": document.original_filename,
        "text": document.extracted_text,
        "extraction_method": document.extraction_method,
        "page_count": document.page_count
    }
