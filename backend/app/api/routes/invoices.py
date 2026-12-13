
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import Document

from app.schemas.invoice import InvoiceExtraction

from app.services.invoice_extractor import (
    extract_invoice
)
from app.services.financial_validator import validate_invoice_financials
from app.services.duplicate_detector import detect_duplicate_invoice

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
        # Step 1: Extract invoice information
        invoice = await extract_invoice(
            document.extracted_text
        )

        structured_data = invoice.model_dump(
            mode="json"
        )

        # Step 2: Financial validation
        validation_result = validate_invoice_financials(
            invoice
        )

        # Step 3: Duplicate detection
        duplicate_result = detect_duplicate_invoice(
            db=db,
            invoice=invoice,
            current_document_id=document.id
        )

        # Step 4: Combine review decisions
        requires_review = (
            invoice.requires_review
            or validation_result["requires_review"]
            or duplicate_result["requires_review"]
        )

        # Step 5: Store all results together
        structured_data["validation"] = validation_result
        structured_data["duplicate_detection"] = duplicate_result

        document.extracted_data = structured_data

        document.status = (
            "review_required"
            if requires_review
            else "invoice_extracted"
        )

        db.commit()
        db.refresh(document)

        return {
            "success": True,
            "document_id": document.id,
            "status": document.status,
            "invoice": {
                key: value
                for key, value in structured_data.items()
                if key not in ("validation", "duplicate_detection")
            },
            "validation": validation_result,
            "duplicate_detection": duplicate_result
        }

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=f"Invoice extraction failed: {str(exc)}"
        )



@router.get("/{document_id}/result")
async def get_invoice_result(
    document_id: str,
    db: Session = Depends(get_db)
):
    document = (
        db.query(Document)
        .filter(Document.id == document_id)
        .first()
    )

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

    stored_data = document.extracted_data

    invoice_data = {
        key: value
        for key, value in stored_data.items()
        if key not in ("validation", "duplicate_detection")
    }

    return {
        "document_id": document.id,
        "filename": document.original_filename,
        "status": document.status,
        "invoice": invoice_data,
        "validation": stored_data.get("validation"),
        "duplicate_detection": stored_data.get("duplicate_detection")
    }
