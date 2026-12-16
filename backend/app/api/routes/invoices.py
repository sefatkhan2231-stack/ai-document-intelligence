
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import Document

from app.services.invoice_extractor import (
    extract_invoice
)
from app.services.financial_validator import validate_invoice_financials
from app.services.duplicate_detector import detect_duplicate_invoice
from app.schemas.invoice import InvoiceExtraction, InvoiceCorrection

from pydantic import BaseModel, Field

from app.services.cross_document_verifier import (
    verify_cross_documents
)

router = APIRouter(
    prefix="/api/v1/invoices",
    tags=["Invoice Extraction"]
)

class CrossDocumentComparisonRequest(BaseModel):
    document_id_a: str = Field(min_length=1)
    document_id_b: str = Field(min_length=1)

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


@router.patch("/{document_id}/corrections")
async def correct_invoice(
    document_id: str,
    correction: InvoiceCorrection,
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
            status_code=409,
            detail="Invoice extraction must be completed first"
        )

    try:
        stored_data = dict(document.extracted_data)

        # Preserve the original extraction before the first correction.
        if "original_extraction" not in stored_data:
            stored_data["original_extraction"] = {
                key: value
                for key, value in stored_data.items()
                if key not in (
                    "validation",
                    "duplicate_detection",
                    "original_extraction",
                    "manually_corrected",
                    "manually_corrected_fields"
                )
            }

        # Keep only fields explicitly submitted by the user.
        updates = correction.model_dump(
            mode="json",
            exclude_unset=True
        )

        if not updates:
            raise HTTPException(
                status_code=422,
                detail="No correction fields provided"
            )

        # Merge corrected fields with the existing extraction.
        invoice_data = {
            key: value
            for key, value in stored_data.items()
            if key not in (
                "validation",
                "duplicate_detection",
                "original_extraction",
                "manually_corrected",
                "manually_corrected_fields"
            )
        }

        invoice_data.update(updates)

        # Validate the complete corrected invoice.
        invoice = InvoiceExtraction.model_validate(invoice_data)

        structured_data = invoice.model_dump(mode="json")

        # Recalculate financial validation.
        validation_result = validate_invoice_financials(invoice)

        # Recheck duplicates using the corrected invoice details.
        duplicate_result = detect_duplicate_invoice(
            db=db,
            invoice=invoice,
            current_document_id=document.id
        )
        # Recalculate review reasons instead of carrying stale ones forward.
        original_review_reasons = stored_data.get(
            "original_extraction", {}
        ).get("review_reasons", [])

        # Keep extraction-related reasons, but remove old system-generated
        # financial and duplicate review reasons.
        extraction_review_reasons = [
            reason
            for reason in original_review_reasons
            if reason not in (
                "Financial validation requires review.",
                "Duplicate invoice detection requires review."
            )
        ]

        review_reasons = list(extraction_review_reasons)

        if validation_result["requires_review"]:
            review_reasons.append(
                "Financial validation requires review."
            )

        if duplicate_result["requires_review"]:
            review_reasons.append(
                "Duplicate invoice detection requires review."
            )

        requires_review = bool(review_reasons)

        structured_data["requires_review"] = requires_review
        structured_data["review_reasons"] = list(
            dict.fromkeys(review_reasons)
        )


        structured_data["validation"] = validation_result
        structured_data["duplicate_detection"] = duplicate_result

        # Preserve correction history metadata.
        structured_data["original_extraction"] = (
            stored_data["original_extraction"]
        )

        previous_fields = stored_data.get(
            "manually_corrected_fields", []
        )

        structured_data["manually_corrected"] = True
        structured_data["manually_corrected_fields"] = list(
            dict.fromkeys(previous_fields + list(updates.keys()))
        )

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
            "manually_corrected": True,
            "corrected_fields": list(updates.keys()),
            "invoice": structured_data
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=f"Invoice correction failed: {str(exc)}"
        )

@router.post("/compare")
async def compare_documents(
    request: CrossDocumentComparisonRequest,
    db: Session = Depends(get_db)
):
    document_a = (
        db.query(Document)
        .filter(Document.id == request.document_id_a)
        .first()
    )

    document_b = (
        db.query(Document)
        .filter(Document.id == request.document_id_b)
        .first()
    )

    if not document_a or not document_b:
        raise HTTPException(
            status_code=404,
            detail="One or both documents were not found."
        )

    if document_a.id == document_b.id:
        raise HTTPException(
            status_code=422,
            detail="Cannot compare a document with itself."
        )

    if not document_a.extracted_data or not document_b.extracted_data:
        raise HTTPException(
            status_code=409,
            detail="Both documents must have completed invoice extraction."
        )

    extension_a = (document_a.file_extension or "").lower().lstrip(".")
    extension_b = (document_b.file_extension or "").lower().lstrip(".")

    supported_pair = (
        extension_a == "pdf" and extension_b == "pdf"
    ) or (
        extension_a == "pdf" and extension_b in ("xlsx", "xls")
    ) or (
        extension_b == "pdf" and extension_a in ("xlsx", "xls")
    )

    if not supported_pair:
        raise HTTPException(
            status_code=422,
            detail=(
                "Supported comparisons are PDF-PDF and PDF-Excel."
            )
        )

    try:
        result = verify_cross_documents(
            document_a=document_a,
            document_b=document_b
        )

        return {
            "success": True,
            "verification": result
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Cross-document verification failed: {str(exc)}"
        )