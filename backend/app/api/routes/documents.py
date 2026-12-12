
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Depends
)

from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.document import Document
from app.services.document_processor import (
    save_upload_file,
    validate_file_integrity
)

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

        try:
            saved = await save_upload_file(file)

            validate_file_integrity(
                saved["file_path"],
                saved["extension"]
            )

            document = Document(
                original_filename=saved[
                    "original_filename"
                ],
                stored_filename=saved[
                    "stored_filename"
                ],
                file_extension=saved["extension"],
                content_type=saved["content_type"],
                file_size=saved["file_size"],
                sha256=saved["sha256"],
                status="uploaded"
            )

            db.add(document)
            db.commit()
            db.refresh(document)

            results.append({
                "success": True,
                "filename": document.original_filename,
                "document": {
                    "id": document.id,
                    "original_filename":
                        document.original_filename,
                    "file_extension":
                        document.file_extension,
                    "file_size": document.file_size,
                    "status": document.status,
                    "created_at": document.created_at,
                    "error_message": None
                },
                "error": None
            })

        except Exception as exc:

            db.rollback()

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
