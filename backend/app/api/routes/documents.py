from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends,
    HTTPException
)

from sqlalchemy.orm import Session

from app.core.security import get_current_visitor, get_owned_document

from app.database.session import get_db
from app.models.document import Document, DocumentStatus

from app.services.document_processor import (
    save_upload_file,
    validate_file_integrity
)

from app.core.queue import document_queue
from app.workers.document_worker import process_document

from app.schemas.dcument import (
    DocumentResponse,
    UploadResponse
)

from app.models.processing_attempt import ProcessingAttempt
from app.schemas.processing_attempt import ProcessingAttemptResponse


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Documents"]
)


@router.post("/upload", response_model=UploadResponse)
async def upload_documents(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor)
):

    results = []

    for file in files:

        saved = None
        document = None
        document_persisted = False

        try:
            # 1. Save uploaded file
            saved = await save_upload_file(file)

            # 2. Validate file integrity
            validate_file_integrity(
                saved["file_path"],
                saved["extension"]
            )

            # 3. Create database record
            document = Document(
                owner_id=visitor_id,
                original_filename=saved["original_filename"],
                stored_filename=saved["stored_filename"],
                file_extension=saved["extension"],
                content_type=saved["content_type"],
                file_size=saved["file_size"],
                sha256=saved["sha256"],
                status=DocumentStatus.UPLOADED,
                processing_progress=0,
                processing_step="Queued for processing"
            )

            db.add(document)
            db.commit()
            db.refresh(document)

            document_persisted = True

            # 4. Mark document as queued
            document.status = DocumentStatus.QUEUED
            db.commit()
            db.refresh(document)

            # 5. Submit background job to RQ
            document_queue.enqueue(
                process_document,
                document.id
            )

            results.append({
                "success": True,
                "filename": document.original_filename,
                "document": {
                    "id": document.id,
                    "original_filename": document.original_filename,
                    "file_extension": document.file_extension,
                    "file_size": document.file_size,
                    "status": document.status,
                    "created_at": document.created_at,
                    "error_message": None,
                    "processing_progress": document.processing_progress,
                    "processing_step": document.processing_step,
                },
                "error": None
            })

        except Exception as exc:

            db.rollback()

            if document_persisted and document:

                # The document exists in the database.
                # Keep its uploaded file if queue submission fails.
                persisted_document = (
                    db.query(Document)
                    .filter(Document.id == document.id)
                    .first()
                )

                if persisted_document:
                    persisted_document.status = DocumentStatus.FAILED
                    persisted_document.error_message = str(exc)
                    db.commit()
                    db.refresh(persisted_document)

                    results.append({
                        "success": False,
                        "filename": persisted_document.original_filename,
                        "document": {
                            "id": persisted_document.id,
                            "original_filename": persisted_document.original_filename,
                            "file_extension": persisted_document.file_extension,
                            "file_size": persisted_document.file_size,
                            "status": persisted_document.status,
                            "created_at": persisted_document.created_at,
                            "error_message": persisted_document.error_message,
                            "processing_progress": persisted_document.processing_progress,
                            "processing_step": persisted_document.processing_step,
                        },
                        "error": str(exc)
                    })

            else:
                # No database record was successfully created.
                # Remove the uploaded file.
                if saved:
                    path = Path(saved["file_path"])

                    if path.exists():
                        path.unlink()

                results.append({
                    "success": False,
                    "filename": file.filename,
                    "document": None,
                    "error": str(exc)
                })

        finally:
            await file.close()

    successful = sum(
        1 for item in results if item["success"]
    )

    return {
        "total_files": len(results),
        "successful": successful,
        "failed": len(results) - successful,
        "results": results
    }


@router.get("/", response_model=list[DocumentResponse])
def list_documents(
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor),
):

    return (
        db.query(Document)
        .filter(Document.owner_id == visitor_id)
        .order_by(Document.created_at.desc())
        .limit(100)
        .all()
    )

@router.post("/{document_id}/reprocess")
def reprocess_document(
    document_id: str,
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor)
):
    # 1. Lock the document row to prevent concurrent retries.
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id,
            Document.owner_id == visitor_id,
        )
        .with_for_update()
        .first()
    )

    # 2. Check whether the document exists.
    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    # 3. Only failed documents can be reprocessed.
    if document.status != DocumentStatus.FAILED:
        raise HTTPException(
            status_code=409,
            detail=(
                "Only failed documents can be reprocessed. "
                f"Current status: {document.status}"
            )
        )

    # 4. Move the document back to the queue.
    document.status = DocumentStatus.QUEUED
    document.error_message = None
    document.processing_progress = 0
    document.processing_step = "Queued for processing"

    db.commit()
    db.refresh(document)

    # 5. Submit the background job.
    try:
        document_queue.enqueue(
            process_document,
            document.id
        )

    except Exception as exc:
        # Queue submission failed. Restore FAILED status.
        db.rollback()

        failed_document = (
            db.query(Document)
            .filter(Document.id == document_id)
            .first()
        )

        if failed_document:
            failed_document.status = DocumentStatus.FAILED
            failed_document.error_message = (
                f"Failed to enqueue retry: {str(exc)}"
            )
            failed_document.processing_step = "Retry queue submission failed"
            db.commit()

        raise HTTPException(
            status_code=503,
            detail="Unable to submit document for reprocessing."
        )

    return {
        "success": True,
        "document_id": document.id,
        "filename": document.original_filename,
        "status": document.status,
        "message": "Document successfully queued for reprocessing."
    }


@router.get(
    "/{document_id}/history",
    response_model=list[ProcessingAttemptResponse]
)
def get_processing_history(
    document_id: str,
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor),
):
    get_owned_document(db, document_id, visitor_id)

    return (
        db.query(ProcessingAttempt)
        .filter(ProcessingAttempt.document_id == document_id)
        .order_by(ProcessingAttempt.attempt_number.desc())
        .all()
    )



@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    visitor_id: str = Depends(get_current_visitor)
):

    return get_owned_document(db, document_id, visitor_id)