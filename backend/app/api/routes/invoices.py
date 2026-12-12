
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import Document

from app.schemas.invoice import InvoiceExtraction

from app.services.invoice_extractor import (
    extract_invoice
)

router = APIRouter(
    prefix="/api/v1/invoices",
    tags=["Invoice Extraction"]
)


@router.post("/{document_id}/extract")
async def extract_invoice_endpoint(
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

    if not document.extracted_text:
        raise HTTPException(
            status_code=409,
            detail="Document must be processed first"
        )

    try:

        invoice = await extract_invoice(
            document.extracted_text
        )

        # Convert Decimal and other values
        # into JSON-compatible representations.
        structured_data = invoice.model_dump(
            mode="json"
        )

        document.extracted_data = structured_data

        if invoice.requires_review:
            document.status = "review_required"
        else:
            document.status = "invoice_extracted"

        db.commit()
        db.refresh(document)

        return {
            "success": True,
            "document_id": document.id,
            "status": document.status,
            "invoice": structured_data
        }

    except Exception as exc:

        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Invoice extraction failed: {str(exc)}"
        )


@router.get("/{document_id}/result")
def get_invoice_result(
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

    if not document.extracted_data:
        raise HTTPException(
            status_code=404,
            detail="Invoice extraction result not found"
        )

    return {
        "document_id": document.id,
        "filename": document.original_filename,
        "status": document.status,
        "invoice": document.extracted_data
    }
