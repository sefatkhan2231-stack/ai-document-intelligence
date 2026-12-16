import pytest

from unittest.mock import AsyncMock, MagicMock

from app.models.document import Document, DocumentStatus
from app.workers.document_worker import claim_document

from types import SimpleNamespace

from app.workers import document_worker

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base


@pytest.fixture(autouse=True)
def block_real_database(monkeypatch):
    def fail():
        raise AssertionError("Test forgot to patch SessionLocal")

    monkeypatch.setattr(document_worker, "SessionLocal", fail)

def fake_save(document):
    """Stand-in for save_extracted_text when the session is a MagicMock."""
    def save(db, document_id, processing_token, **values):
        for name, value in values.items():
            setattr(document, name, value)
        return True

    return save


def fake_save_result(document):
    """Stand-in for save_invoice_result when the session is a MagicMock."""
    def save(db, document_id, processing_token, structured_data,
             requires_review):
        document.extracted_data = structured_data
        document.status = (
            DocumentStatus.REVIEW_REQUIRED
            if requires_review
            else DocumentStatus.INVOICE_EXTRACTED
        )
        document.error_message = None
        return True

    return save


def fake_save_failure(document):
    def save(db, document_id, processing_token, error_message):
        document.status = DocumentStatus.FAILED
        document.error_message = error_message

    return save


def test_claim_document_success():
    db = MagicMock()

    db.execute.return_value.rowcount = 1

    result = claim_document(
        db=db,
        document_id="document-123"
    )

    # A successful claim returns a UUID token.
    assert isinstance(result, str)
    assert len(result) == 36
    db.execute.assert_called_once()
    db.commit.assert_called_once()


def test_claim_document_already_claimed():
    db = MagicMock()

    # No rows were updated because the document
    # was not in an eligible status.
    db.execute.return_value.rowcount = 0

    result = claim_document(
        db=db,
        document_id="document-123"
    )

    assert result is None
    db.execute.assert_called_once()
    db.commit.assert_called_once()


def test_process_document_stops_if_already_claimed(monkeypatch):
    db = MagicMock()

    document = SimpleNamespace(
        owner_id="11111111-1111-4111-8111-111111111111",
        id="document-123",
        status=DocumentStatus.PROCESSING
    )

    # Simulate another worker already owning this document.
    db.execute.return_value.rowcount = 0
    db.query.return_value.filter.return_value.first.return_value = document

    extract_mock = MagicMock()

    monkeypatch.setattr(document_worker, "SessionLocal", lambda: db)
    monkeypatch.setattr(document_worker, "extract_document", extract_mock)

    result = document_worker.process_document("document-123")

    assert result["success"] is False
    assert result["status"] == DocumentStatus.PROCESSING

    # The worker must not start document extraction.
    extract_mock.assert_not_called()

    db.close.assert_called_once()


def test_process_document_success(monkeypatch, tmp_path):
    db = MagicMock()

    document = SimpleNamespace(
        owner_id="11111111-1111-4111-8111-111111111111",
        id="document-123",
        status=DocumentStatus.PROCESSING,
        stored_filename="invoice.pdf",
        extracted_text=None,
        page_count=0,
        extraction_method=None,
        extracted_at=None,
        extracted_data=None,
        error_message=None
    )

    monkeypatch.setattr(
        document_worker, "save_extracted_text", fake_save(document)
    )

    monkeypatch.setattr(
        document_worker, "save_invoice_result", fake_save_result(document)
    )

    db.execute.return_value.rowcount = 1
    db.query.return_value.filter.return_value.first.return_value = document

    # Create a temporary file so the worker can find it.
    invoice_file = tmp_path / "invoice.pdf"
    invoice_file.touch()

    monkeypatch.setattr(
        document_worker.settings,
        "UPLOAD_DIR",
        str(tmp_path)
    )

    # Mock text extraction.
    monkeypatch.setattr(
        document_worker,
        "extract_document",
        lambda path: {
            "text": "Invoice INV-1001. Total: 1000 BDT",
            "total_pages": 1,
            "extraction_method": "digital_pdf"
        }
    )

    # Mock invoice extraction.
    invoice = SimpleNamespace(
        requires_review=False,
        model_dump=lambda mode: {
            "invoice_number": "INV-1001",
            "total": "1000"
        }
    )

    monkeypatch.setattr(
        document_worker,
        "extract_invoice",
        AsyncMock(return_value=invoice)
    )

    # Mock financial validation.
    monkeypatch.setattr(
        document_worker,
        "validate_invoice_financials",
        lambda invoice: {
            "requires_review": False,
            "document_valid": True
        }
    )

    # Mock duplicate detection.
    monkeypatch.setattr(
        document_worker,
        "detect_duplicate_invoice",
        lambda **kwargs: {
            "requires_review": False,
            "duplicate_found": False,
            "classification": "no_duplicate"
        }
    )

    monkeypatch.setattr(
        document_worker,
        "SessionLocal",
        lambda: db
    )

    monkeypatch.setattr(
        document_worker,
        "store_document_chunks",
        lambda db, document_id, text: 2
    )

    result = document_worker.process_document("document-123")

    assert result["success"] is True
    assert result["status"] == DocumentStatus.INVOICE_EXTRACTED

    assert document.extracted_text == "Invoice INV-1001. Total: 1000 BDT"
    assert document.page_count == 1
    assert document.extraction_method == "digital_pdf"

    assert document.extracted_data["invoice_number"] == "INV-1001"
    assert document.extracted_data["validation"]["document_valid"] is True
    assert document.extracted_data["duplicate_detection"]["duplicate_found"] is False

    assert document.error_message is None
    db.close.assert_called_once()


def test_process_document_preserves_text_when_invoice_extraction_fails(
    monkeypatch,
    tmp_path
):
    db = MagicMock()

    document = SimpleNamespace(
        owner_id="11111111-1111-4111-8111-111111111111",
        id="document-456",
        status=DocumentStatus.PROCESSING,
        stored_filename="invoice.pdf",
        extracted_text=None,
        page_count=0,
        extraction_method=None,
        extracted_at=None,
        extracted_data=None,
        error_message=None
    )

    monkeypatch.setattr(
        document_worker, "save_extracted_text", fake_save(document)
    )

    monkeypatch.setattr(
        document_worker, "save_failure", fake_save_failure(document)
    )

    db.execute.return_value.rowcount = 1
    db.query.return_value.filter.return_value.first.return_value = document

    invoice_file = tmp_path / "invoice.pdf"
    invoice_file.touch()

    monkeypatch.setattr(
        document_worker.settings,
        "UPLOAD_DIR",
        str(tmp_path)
    )

    monkeypatch.setattr(
        document_worker,
        "extract_document",
        lambda path: {
            "text": "Invoice INV-1002. Total: 2500 BDT",
            "total_pages": 1,
            "extraction_method": "digital_pdf"
        }
    )

    monkeypatch.setattr(
        document_worker,
        "extract_invoice",
        AsyncMock(
            side_effect=RuntimeError("Invoice extraction failed")
        )
    )

    monkeypatch.setattr(
        document_worker,
        "SessionLocal",
        lambda: db
    )

    with pytest.raises(
        RuntimeError,
        match="Invoice extraction failed"
    ):
        document_worker.process_document("document-456")

    assert document.extracted_text == (
        "Invoice INV-1002. Total: 2500 BDT"
    )

    assert document.status == DocumentStatus.FAILED

    assert document.error_message == "Invoice extraction failed"

    db.close.assert_called_once()


def test_retry_reuses_existing_extracted_text(monkeypatch, tmp_path):
    db = MagicMock()

    saved_text = "Invoice INV-1003. Total: 3500 BDT"

    document = SimpleNamespace(
        owner_id="11111111-1111-4111-8111-111111111111",
        id="document-789",
        status=DocumentStatus.TEXT_EXTRACTED,
        stored_filename="invoice.pdf",
        extracted_text=saved_text,
        page_count=1,
        extraction_method="digital_pdf",
        extracted_at=None,
        extracted_data=None,
        error_message="Previous invoice extraction failed"
    )

    monkeypatch.setattr(
        document_worker, "save_invoice_result", fake_save_result(document)
    )

    db.execute.return_value.rowcount = 1
    db.query.return_value.filter.return_value.first.return_value = document

    # The worker still checks that the original file exists.
    invoice_file = tmp_path / "invoice.pdf"
    invoice_file.touch()

    monkeypatch.setattr(
        document_worker.settings,
        "UPLOAD_DIR",
        str(tmp_path)
    )

    # OCR must not run again.
    extract_mock = MagicMock(
        side_effect=AssertionError("OCR should not run during retry")
    )

    monkeypatch.setattr(
        document_worker,
        "extract_document",
        extract_mock
    )

    invoice = SimpleNamespace(
        requires_review=False,
        model_dump=lambda mode: {
            "invoice_number": "INV-1003",
            "total": "3500"
        }
    )

    invoice_mock = AsyncMock(return_value=invoice)

    monkeypatch.setattr(
        document_worker,
        "extract_invoice",
        invoice_mock
    )

    monkeypatch.setattr(
        document_worker,
        "validate_invoice_financials",
        lambda invoice: {
            "requires_review": False,
            "document_valid": True
        }
    )

    monkeypatch.setattr(
        document_worker,
        "detect_duplicate_invoice",
        lambda **kwargs: {
            "requires_review": False,
            "duplicate_found": False,
            "classification": "no_duplicate"
        }
    )

    monkeypatch.setattr(
        document_worker,
        "SessionLocal",
        lambda: db
    )

    result = document_worker.process_document("document-789")

    assert result["success"] is True

    extract_mock.assert_not_called()
    invoice_mock.assert_awaited_once_with(saved_text)

    assert document.extracted_text == saved_text
    assert document.status == DocumentStatus.INVOICE_EXTRACTED
    assert document.error_message is None

    db.close.assert_called_once()

def test_verify_document_ownership_with_real_database():

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    try:
        document = Document(
            id="document-owner-test",
            original_filename="invoice.pdf",
            stored_filename="invoice.pdf",
            file_extension=".pdf",
            content_type="application/pdf",
            file_size=1000,
            sha256="a" * 64,
            status=DocumentStatus.PROCESSING,
            processing_token="worker-token-A"
        )

        db.add(document)
        db.commit()

        # Correct owner must pass.
        assert document_worker.verify_document_ownership(
            db,
            "document-owner-test",
            "worker-token-A"
        ) is True

        # Incorrect owner must fail.
        assert document_worker.verify_document_ownership(
            db,
            "document-owner-test",
            "worker-token-B"
        ) is False

        # A completed document must not remain claimable.
        document.status = DocumentStatus.INVOICE_EXTRACTED
        db.commit()

        assert document_worker.verify_document_ownership(
            db,
            "document-owner-test",
            "worker-token-A"
        ) is False

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

def test_save_extracted_text_rejects_stale_worker():

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()

    try:
        document = Document(
            id="document-stale-test",
            original_filename="invoice.pdf",
            stored_filename="invoice.pdf",
            file_extension=".pdf",
            content_type="application/pdf",
            file_size=1000,
            sha256="b" * 64,
            status=DocumentStatus.PROCESSING,
            processing_token="worker-B",
            extracted_text="Text saved by worker B"
        )

        db.add(document)
        db.commit()

        # Worker A has an outdated token.
        result = document_worker.save_extracted_text(
            db=db,
            document_id="document-stale-test",
            processing_token="worker-A",
            extracted_text="Text from stale worker A",
            page_count=2,
            extraction_method="ocr"
        )

        assert result is False

        db.refresh(document)

        # Worker B's saved text must remain unchanged.
        assert document.extracted_text == "Text saved by worker B"

        # The current owner can still update the text.
        result = document_worker.save_extracted_text(
            db=db,
            document_id="document-stale-test",
            processing_token="worker-B",
            extracted_text="Updated text from worker B",
            page_count=3,
            extraction_method="hybrid"
        )

        assert result is True

        db.refresh(document)

        assert document.extracted_text == "Updated text from worker B"
        assert document.page_count == 3
        assert document.extraction_method == "hybrid"

    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

@pytest.mark.parametrize(
    "text, expected",
    [
        ("saved text", DocumentStatus.TEXT_EXTRACTED),
        (None, DocumentStatus.FAILED),
    ]
)
def test_save_failure_rejects_stale_worker(text, expected):
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    try:
        document = Document(
            id="document-failure-test",
            original_filename="invoice.pdf",
            stored_filename="invoice.pdf",
            file_extension=".pdf",
            content_type="application/pdf",
            file_size=1000,
            sha256="c" * 64,
            status=DocumentStatus.PROCESSING,
            processing_token="worker-B",
            extracted_text=text
        )
        db.add(document)
        db.commit()

        save = document_worker.save_failure

        assert save(db, document.id, "worker-A", "stale") is False
        db.refresh(document)
        assert document.status == DocumentStatus.PROCESSING
        assert document.error_message is None

        assert save(db, document.id, "worker-B", "boom") is True
        db.refresh(document)
        assert document.status == expected
        assert document.error_message == "boom"

    finally:
        db.close()
        engine.dispose()

def test_claim_document_rolls_back_on_error():
    db = MagicMock()
    db.execute.side_effect = RuntimeError("database down")

    with pytest.raises(RuntimeError, match="database down"):
        claim_document(db, "document-123")

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_save_invoice_result_rejects_stale_worker():
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    try:
        document = Document(
            id="document-result-test",
            original_filename="invoice.pdf",
            stored_filename="invoice.pdf",
            file_extension=".pdf",
            content_type="application/pdf",
            file_size=1000,
            sha256="d" * 64,
            status=DocumentStatus.PROCESSING,
            processing_token="worker-B"
        )
        db.add(document)
        db.commit()

        save = document_worker.save_invoice_result

        assert save(db, document.id, "worker-A", {"total": "1"}, False) is False
        db.refresh(document)
        assert document.status == DocumentStatus.PROCESSING
        assert document.extracted_data is None

        assert save(db, document.id, "worker-B", {"total": "2"}, False) is True
        db.refresh(document)
        assert document.status == DocumentStatus.INVOICE_EXTRACTED
        assert document.extracted_data == {"total": "2"}

    finally:
        db.close()
        engine.dispose()