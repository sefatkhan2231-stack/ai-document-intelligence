
import uuid

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    Text,
    func,
    Boolean,
    JSON
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base



class DocumentStatus:
    UPLOADED = "uploaded"
    QUEUED = "queued"
    PROCESSING = "processing"
    TEXT_EXTRACTED = "text_extracted"
    PROCESSED = "processed"
    INVOICE_EXTRACTED = "invoice_extracted"
    REVIEW_REQUIRED = "review_required"
    FAILED = "failed"


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    file_extension: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    content_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    file_size: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    sha256: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default=DocumentStatus.UPLOADED,
        index=True
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    processing_token: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True
    )

    processing_started_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    processing_progress: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    processing_step: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )


    extracted_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    page_count: Mapped[int] = mapped_column(
        Integer,
        default=0
    )

    extraction_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True
    )

    extracted_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    extracted_data: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True
    )

    owner_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        index=True
    )