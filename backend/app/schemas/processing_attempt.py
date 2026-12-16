
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProcessingAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    attempt_number: int
    status: str
    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None
    error_message: str | None
    created_at: datetime
