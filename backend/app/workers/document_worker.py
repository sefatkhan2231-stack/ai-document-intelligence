import asyncio
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import update, func, Integer

from app.core.config import settings
from app.database.session import SessionLocal
from app.models.document import Document, DocumentStatus
from app.models.processing_attempt import ProcessingAttempt

from app.services.document_extractor import extract_document
from app.services.invoice_extractor import extract_invoice
from app.services.financial_validator import (
    validate_invoice_financials
)
from app.services.duplicate_detector import (
    detect_duplicate_invoice
)

from app.services.vector_store import store_document_chunks

logger = logging.getLogger(__name__)



def claim_document(db, document_id: str) -> str | None:
    """Atomically claim a document and create its processing attempt."""

    token = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)

    try:
        result = db.execute(
            update(Document)
            .where(
                Document.id == document_id,
                Document.status.in_([
                    DocumentStatus.UPLOADED,
                    DocumentStatus.QUEUED,
                    DocumentStatus.TEXT_EXTRACTED,
                    DocumentStatus.FAILED,
                ]),
            )
            .values(
                status=DocumentStatus.PROCESSING,
                processing_token=token,
                processing_started_at=started_at,
                processing_progress=5,
                processing_step="Starting document processing",
                error_message=None,
            )
        )

        claimed = result.rowcount == 1

        if claimed:
            previous_attempts = (
                db.query(ProcessingAttempt)
                .filter(
                    ProcessingAttempt.document_id == document_id
                )
                .all()
            )

            attempt = ProcessingAttempt(
                document_id=document_id,
                attempt_number=len(previous_attempts) + 1,
                processing_token=token,
                status="processing",
                started_at=started_at,
            )

            db.add(attempt)

        db.commit()

    except Exception:
        db.rollback()
        raise

    return token if claimed else None


def update_processing_progress(
    db,
    document_id: str,
    processing_token: str,
    progress: int,
    step: str
) -> bool:
    """
    Update progress only if this worker still owns the document.
    """

    result = db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_token == processing_token
        )
        .values(
            processing_progress=progress,
            processing_step=step
        )
    )

    db.commit()

    if result.rowcount != 1:
        raise RuntimeError(
            "Document processing ownership was lost while updating progress."
        )

    return True

def verify_document_ownership(
    db,
    document_id: str,
    processing_token: str
) -> bool:
    """
    Check whether this worker still owns the document.
    """

    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_token == processing_token
        )
        .first()
    )

    return document is not None

def lock_document_ownership(
    db,
    document_id: str,
    processing_token: str
) -> bool:
    """
    Lock the document row while this worker performs
    semantic indexing.
    """

    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_token == processing_token
        )
        .with_for_update()
        .first()
    )

    return document is not None

def save_extracted_text(
    db,
    document_id: str,
    processing_token: str,
    extracted_text: str,
    page_count: int,
    extraction_method: str
) -> bool:
    """
    Save extracted text only if this worker still owns the document.
    """

    result = db.execute(
        update(Document)
        .where(
            Document.id == document_id,
            Document.status == DocumentStatus.PROCESSING,
            Document.processing_token == processing_token
        )
        .values(
            extracted_text=extracted_text,
            page_count=page_count,
            extraction_method=extraction_method,
            extracted_at=datetime.now(timezone.utc)
        )
    )

    db.commit()

    return result.rowcount == 1


def save_invoice_result(
    db,
    document_id: str,
    processing_token: str,
    structured_data: dict,
    requires_review: bool,
) -> bool:
    """Save invoice results and complete the matching attempt."""

    now = datetime.now(timezone.utc)

    final_status = (
        DocumentStatus.REVIEW_REQUIRED
        if requires_review
        else DocumentStatus.INVOICE_EXTRACTED
    )

    try:
        result = db.execute(
            update(Document)
            .where(
                Document.id == document_id,
                Document.status == DocumentStatus.PROCESSING,
                Document.processing_token == processing_token,
            )
            .values(
                extracted_data=structured_data,
                status=final_status,
                error_message=None,
                processing_progress=100,
                processing_step="Completed",
                processing_token=None,
                processing_started_at=None,
            )
        )

        if result.rowcount != 1:
            db.rollback()
            return False

        db.execute(
            update(ProcessingAttempt)
            .where(
                ProcessingAttempt.document_id == document_id,
                ProcessingAttempt.processing_token == processing_token,
                ProcessingAttempt.status == "processing",
            )
            .values(
                status="completed",
                completed_at=now,
                duration_ms=func.cast(
                    func.extract(
                        "epoch",
                        now - ProcessingAttempt.started_at,
                    ) * 1000,
                    Integer,
                ),
                error_message=None,
            )
        )

        db.commit()
        return True

    except Exception:
        db.rollback()
        raise




def save_failure(
    db,
    document_id: str,
    processing_token: str,
    error_message: str
) -> bool:
    """
    Record a failure only if this worker still owns the document.
    """

    owned = (
        Document.id == document_id,
        Document.status == DocumentStatus.PROCESSING,
        Document.processing_token == processing_token
    )

    document = db.query(Document).filter(*owned).first()

    if document is None:
        return False

    # Keep TEXT_EXTRACTED when there is saved text to retry from
    result = db.execute(
        update(Document)
        .where(*owned)
        .values(
            status=(
                DocumentStatus.TEXT_EXTRACTED
                if document.extracted_text
                else DocumentStatus.FAILED
            ),
            error_message=error_message,
            processing_step="Processing failed",
            processing_token=None,
            processing_started_at=None
        )
    )

    db.commit()

    return result.rowcount == 1



def process_document(document_id: str) -> dict:
    """
    Process one document from text extraction
    through invoice extraction and validation.
    """

    db = SessionLocal()

    # 1. Atomically claim the document. This stays outside the main
    # try block, so a refused claim never changes another worker's row.
    try:
        processing_token = claim_document(db, document_id)

        document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if not document:
            raise ValueError(f"Document not found: {document_id}")

        if processing_token is None:
            result = {
                "success": False,
                "document_id": document_id,
                "status": document.status,
                "message": "Document could not be claimed."
            }
            db.close()
            return result

    except Exception:
        db.rollback()
        db.close()
        raise

    try:
                # A retry reuses saved text instead of running OCR again.
        extracted_text = document.extracted_text

        if not extracted_text or not extracted_text.strip():

            # 2. Locate the uploaded file.
            file_path = (
                Path(settings.UPLOAD_DIR)
                / document.stored_filename
            )

            if not file_path.exists():
                raise FileNotFoundError(
                    f"Uploaded file not found: {file_path}"
                )

            update_processing_progress(
                db,
                document_id,
                processing_token,
                25,
                "Extracting document text"
            )

            # 3. Extract text.
            extraction_result = extract_document(str(file_path))
            extracted_text = extraction_result["text"]

            update_processing_progress(
                db,
                document_id,
                processing_token,
                45,
                "Document text extracted"
            )

            if not extracted_text or not extracted_text.strip():
                raise ValueError(
                    "No text could be extracted from the document."
                )

            # 4. Verify ownership before saving the text checkpoint.
            if not verify_document_ownership(
                db,
                document_id,
                processing_token
            ):
                raise RuntimeError(
                    "Document processing ownership was lost."
                )

            # 4. Save the text checkpoint atomically.
            page_count = (
                extraction_result.get("total_pages")
                or extraction_result.get("row_count")
                or 0
            )

            saved = save_extracted_text(
                db=db,
                document_id=document_id,
                processing_token=processing_token,
                extracted_text=extracted_text,
                page_count=page_count,
                extraction_method=extraction_result["extraction_method"]
            )

            if not saved:
                raise RuntimeError(
                    "Document processing ownership was lost "
                    "before saving extracted text."
                )

            db.refresh(document)

        else:
            update_processing_progress(
                db,
                document_id,
                processing_token,
                45,
                "Resuming with saved document text"
            )
        update_processing_progress(
            db,
            document_id,
            processing_token,
            55,
            "Preparing semantic search indexing"
        )

        # 5. Generate and store semantic-search chunks.
        if not lock_document_ownership(
            db,
            document_id,
            processing_token
        ):
            raise RuntimeError(
                "Document processing ownership was lost "
                "before semantic indexing."
            )

        chunk_count = store_document_chunks(
            db=db,
            document_id=document_id,
            text=extracted_text
        )

        db.commit()

        logger.info(
            "Stored %s semantic chunks for document %s",
            chunk_count,
            document_id
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            65,
            "Semantic indexing completed"
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            70,
            "Extracting invoice information with AI"
        )


        # 5. Extract invoice information.
        invoice = asyncio.run(
            extract_invoice(extracted_text)
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            80,
            "Invoice extraction completed"
        )

        structured_data = invoice.model_dump(
            mode="json"
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            85,
            "Validating invoice totals and line items"
        )

        # 6. Validate financial information.
        validation_result = validate_invoice_financials(
            invoice
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            88,
            "Financial validation completed"
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            90,
            "Checking for duplicate invoices"
        )

        # 7. Detect duplicate invoices.
        duplicate_result = detect_duplicate_invoice(
            db=db,
            invoice=invoice,
            current_document_id=document.id,
            owner_id=document.owner_id
        )

        update_processing_progress(
            db,
            document_id,
            processing_token,
            93,
            "Duplicate detection completed"
        )

        # 8. Combine review decisions.
        requires_review = (
            invoice.requires_review
            or validation_result["requires_review"]
            or duplicate_result["requires_review"]
        )

        # Synchronize the top-level review information.
        review_reasons = list(
            structured_data.get("review_reasons") or []
        )

        if invoice.requires_review:
            review_reasons.append(
                "Invoice extraction requires review."
            )

        if validation_result["requires_review"]:
            review_reasons.append(
                "Financial validation requires review."
            )

        if duplicate_result["requires_review"]:
            review_reasons.append(
                "Duplicate invoice detection requires review."
            )

        structured_data["requires_review"] = requires_review
        structured_data["review_reasons"] = list(dict.fromkeys(review_reasons))

        structured_data["validation"] = validation_result
        structured_data["duplicate_detection"] = duplicate_result

        update_processing_progress(
            db,
            document_id,
            processing_token,
            95,
            "Saving invoice results"
        )

        # 9. Save final results atomically.
        saved = save_invoice_result(
            db=db,
            document_id=document_id,
            processing_token=processing_token,
            structured_data=structured_data,
            requires_review=requires_review
        )

        if not saved:
            raise RuntimeError(
                "Document processing ownership was lost "
                "before saving invoice results."
            )

        return {
            "success": True,
            "document_id": document_id,
            "status": (
                DocumentStatus.REVIEW_REQUIRED
                if requires_review
                else DocumentStatus.INVOICE_EXTRACTED
            )
        }

    
    except Exception as exc:
        try:
            db.rollback()
            save_failure(db, document_id, processing_token, str(exc))
        except Exception:
            # Never hide the original error
            logger.exception("Could not save failure for %s", document_id)

        raise

    finally:
        db.close()