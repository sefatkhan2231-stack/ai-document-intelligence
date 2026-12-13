
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends
)

from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import Document, DocumentStatus

from app.services.document_processor import (
    save_upload_file,
    validate_file_integrity
)

from app.core.queue import document_queue
from app.workers.document_worker import process_document


router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Documents"]
)


@router.post("/upload")
async def upload_documents(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db)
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
                original_filename=saved["original_filename"],
                stored_filename=saved["stored_filename"],
                file_extension=saved["extension"],
                content_type=saved["content_type"],
                file_size=saved["file_size"],
                sha256=saved["sha256"],
                status=DocumentStatus.UPLOADED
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
                    "error_message": None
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
                            "error_message": persisted_document.error_message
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


@router.get("/")
def list_documents(
    db: Session = Depends(get_db)
):

    return (
        db.query(Document)
        .order_by(Document.created_at.desc())
        .limit(100)
        .all()
    )


@router.get("/{document_id}")
def get_document(
    document_id: str,
    db: Session = Depends(get_db)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if not document:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return document
