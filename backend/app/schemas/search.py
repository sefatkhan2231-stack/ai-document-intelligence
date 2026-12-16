
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class SearchDocumentResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    file_extension: str
    file_size: int
    status: str
    created_at: datetime
    page_count: int
    extraction_method: str | None = None


class SearchResponse(BaseModel):
    query: str
    total: int
    page: int
    page_size: int
    results: list[SearchDocumentResult]
