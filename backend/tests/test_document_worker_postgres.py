from types import SimpleNamespace
import uuid

import pytest
from sqlalchemy.orm import sessionmaker
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DBAPIError

from app.models.document import Document, DocumentStatus
from app.models.document_chunk import DocumentChunk
from app.workers import document_worker

from unittest.mock import AsyncMock, MagicMock

from app.services.vector_store import store_document_chunks


def test_worker_retry_reuses_text_and_replaces_existing_chunks(
    postgres_db,
    monkeypatch,
):
    document_id = str(uuid.uuid4())

    saved_text = (
        "Supplier: ABC Corporation. "
        "Invoice Number: INV-1003. "
        "Subtotal: 3500. Tax: 0. Total: 3500 BDT. "
    ) * 20

    # Start with a document that previously failed invoice extraction.
    document = Document(
        id=document_id,
        original_filename="retry-invoice.pdf",
        stored_filename="retry-invoice.pdf",
        file_extension=".pdf",
        file_size=100,
        sha256="b" * 64,
        status=DocumentStatus.TEXT_EXTRACTED,
        extracted_text=saved_text,
        page_count=1,
        extraction_method="digital_pdf",
        error_message="Previous invoice extraction failed",
    )

    postgres_db.add(document)
    postgres_db.flush()

    # Create existing chunks, simulating the previous processing attempt.
    initial_count = store_document_chunks(
        db=postgres_db,
        document_id=document_id,
        text=saved_text,
    )
    postgres_db.commit()

    assert initial_count > 0

    old_chunk_ids = {
        chunk.id
        for chunk in (
            postgres_db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .all()
        )
    }

    assert len(old_chunk_ids) == initial_count

    # Give the worker an independent session on the test connection.
    connection = postgres_db.connection()

    WorkerSessionLocal = sessionmaker(
        bind=connection,
        autoflush=False,
        autocommit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        document_worker,
        "SessionLocal",
        WorkerSessionLocal,
    )

    # OCR must never run because extracted_text already exists.
    extract_mock = MagicMock(
        side_effect=AssertionError("OCR must not run during retry")
    )

    monkeypatch.setattr(
        document_worker,
        "extract_document",
        extract_mock,
    )

    # Simulate successful invoice extraction.
    invoice = SimpleNamespace(
        requires_review=False,
        model_dump=lambda mode: {
            "invoice_number": "INV-1003",
            "total": "3500",
        },
    )

    invoice_mock = AsyncMock(return_value=invoice)

    monkeypatch.setattr(
        document_worker,
        "extract_invoice",
        invoice_mock,
    )

    monkeypatch.setattr(
        document_worker,
        "validate_invoice_financials",
        lambda invoice: {
            "requires_review": False,
            "document_valid": True,
        },
    )

    monkeypatch.setattr(
        document_worker,
        "detect_duplicate_invoice",
        lambda **kwargs: {
            "requires_review": False,
            "duplicate_found": False,
            "classification": "no_duplicate",
        },
    )

    # Run the real worker and real vector-store implementation.
    result = document_worker.process_document(document_id)

    assert result["success"] is True
    assert result["status"] == DocumentStatus.INVOICE_EXTRACTED

    # OCR was skipped; invoice extraction reused saved text.
    extract_mock.assert_not_called()
    invoice_mock.assert_awaited_once_with(saved_text)

    # Check final PostgreSQL document state.
    postgres_db.expire_all()

    saved_document = postgres_db.get(Document, document_id)

    assert saved_document.status == DocumentStatus.INVOICE_EXTRACTED
    assert saved_document.extracted_text == saved_text
    assert saved_document.error_message is None
    assert saved_document.processing_token is None
    assert saved_document.extracted_data["invoice_number"] == "INV-1003"

    # Existing chunks must be replaced, not duplicated.
    new_chunks = (
        postgres_db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .all()
    )

    new_chunk_ids = {chunk.id for chunk in new_chunks}

    assert len(new_chunks) == initial_count
    assert len(new_chunk_ids) == initial_count
    assert old_chunk_ids.isdisjoint(new_chunk_ids)



def test_worker_preserves_text_and_chunks_when_invoice_extraction_fails(
    postgres_db,
    monkeypatch,
    tmp_path,
):
    document_id = str(uuid.uuid4())
    filename = "worker-integration-test.pdf"

    extracted_text = (
        "Supplier: ABC Corporation. "
        "Invoice Number: INV-1001. "
        "Subtotal: 5000. Tax: 250. Total: 5250. "
    ) * 20

    # Create a real uploaded file for the worker.
    (tmp_path / filename).write_bytes(b"fake PDF content")

    monkeypatch.setattr(
        document_worker.settings,
        "UPLOAD_DIR",
        str(tmp_path),
    )

    # Create a real document in PostgreSQL.
    document = Document(
        id=document_id,
        original_filename=filename,
        stored_filename=filename,
        file_extension=".pdf",
        file_size=100,
        sha256="a" * 64,
        status=DocumentStatus.UPLOADED,
    )

    postgres_db.add(document)
    postgres_db.flush()

    # Give the worker its own session on the fixture's connection.
    connection = postgres_db.connection()

    WorkerSessionLocal = sessionmaker(
        bind=connection,
        autoflush=False,
        autocommit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        document_worker,
        "SessionLocal",
        WorkerSessionLocal,
    )

    # Avoid real PDF extraction; test the worker and database behavior.
    monkeypatch.setattr(
        document_worker,
        "extract_document",
        lambda file_path: {
            "text": extracted_text,
            "total_pages": 1,
            "extraction_method": "digital_pdf",
        },
    )

    # Simulate a failure after text extraction and vector indexing.
    async def fail_invoice_extraction(text):
        raise RuntimeError("Simulated invoice extraction failure")

    monkeypatch.setattr(
        document_worker,
        "extract_invoice",
        fail_invoice_extraction,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated invoice extraction failure",
    ):
        document_worker.process_document(document_id)

    # Refresh database state after the worker's commits.
    postgres_db.expire_all()

    saved_document = postgres_db.get(Document, document_id)

    assert saved_document is not None
    assert saved_document.status == DocumentStatus.TEXT_EXTRACTED
    assert saved_document.extracted_text == extracted_text
    assert saved_document.error_message is not None
    assert saved_document.processing_token is None

    chunks = (
        postgres_db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .all()
    )

    assert len(chunks) > 0
    assert all(chunk.embedding is not None for chunk in chunks)


def test_document_ownership_lock_blocks_competing_worker(
    postgres_engine,
):
    document_id = str(uuid.uuid4())
    worker_a_token = str(uuid.uuid4())
    worker_b_token = str(uuid.uuid4())

    Session = sessionmaker(bind=postgres_engine, autoflush=False)

    # Committed data, because two independent connections
    # must see the same row.
    with postgres_engine.begin() as connection:
        connection.execute(
            Document.__table__.insert().values(
                id=document_id,
                original_filename="concurrency-test.pdf",
                stored_filename="concurrency-test.pdf",
                file_extension=".pdf",
                file_size=100,
                sha256=uuid.uuid4().hex * 2,
                status=DocumentStatus.PROCESSING,
                processing_token=worker_a_token,
            )
        )

    change_owner = (
        update(Document)
        .where(Document.id == document_id)
        .values(processing_token=worker_b_token)
    )

    try:
        with Session() as db_a, Session() as db_b:
            # A takes the row lock and keeps its transaction open.
            assert document_worker.lock_document_ownership(
                db=db_a,
                document_id=document_id,
                processing_token=worker_a_token,
            )

            # Without a timeout, B would wait forever.
            db_b.execute(text("SET LOCAL lock_timeout = '500ms'"))

            with pytest.raises(DBAPIError) as error:
                db_b.execute(change_owner)

            # 55P03 is PostgreSQL's lock_not_available.
            assert error.value.orig.sqlstate == "55P03"

            db_b.rollback()
            db_a.rollback()  # release the lock

            # Now B can update.
            db_b.execute(change_owner)
            db_b.commit()

            token = db_b.scalar(
                select(Document.processing_token)
                .where(Document.id == document_id)
            )
            assert token == worker_b_token

    finally:
        with postgres_engine.begin() as connection:
            connection.execute(
                delete(Document).where(Document.id == document_id)
            )