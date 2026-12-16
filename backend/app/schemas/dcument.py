from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):

    id: str
    original_filename: str
    file_extension: str
    file_size: int
    status: str
    created_at: datetime | None = None
    error_message: str | None = None
    processing_progress: int = 0
    processing_step: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UploadItemResponse(BaseModel):

    success: bool
    filename: str
    document: DocumentResponse | None = None
    error: str | None = None


class UploadResponse(BaseModel):

    total_files: int
    successful: int
    failed: int
    results: list[UploadItemResponse]