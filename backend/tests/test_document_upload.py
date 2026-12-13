
import pytest

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fastapi.testclient import TestClient

from app.main import app
from app.database.session import Base, get_db

from unittest.mock import AsyncMock, MagicMock

from app.api.routes import documents
from app.models.document import Document, DocumentStatus


@pytest.fixture
def test_db():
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
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(test_db):
    def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()



def test_successful_upload_creates_document_and_enqueues_job(
    client,
    test_db,
    monkeypatch
):
    # Mock file saving
    monkeypatch.setattr(
        documents,
        "save_upload_file",
        AsyncMock(return_value={
            "file_path": "fake_invoice.pdf",
            "original_filename": "invoice.pdf",
            "stored_filename": "stored_invoice.pdf",
            "extension": ".pdf",
            "content_type": "application/pdf",
            "file_size": 1024,
            "sha256": "a" * 64
        })
    )

    # Mock file validation
    monkeypatch.setattr(
        documents,
        "validate_file_integrity",
        MagicMock()
    )

    # Mock Redis queue
    enqueue_mock = MagicMock()

    monkeypatch.setattr(
        documents.document_queue,
        "enqueue",
        enqueue_mock
    )

    response = client.post(
        "/api/v1/documents/upload",
        files=[
            (
                "files",
                (
                    "invoice.pdf",
                    b"fake pdf content",
                    "application/pdf"
                )
            )
        ]
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 1
    assert data["failed"] == 0

    uploaded_document = test_db.query(Document).first()

    assert uploaded_document is not None
    assert uploaded_document.original_filename == "invoice.pdf"
    assert uploaded_document.status == DocumentStatus.QUEUED

    enqueue_mock.assert_called_once()

    args, kwargs = enqueue_mock.call_args

    assert args[0] == documents.process_document
    assert args[1] == uploaded_document.id



def test_queue_failure_marks_document_as_failed(
    client,
    test_db,
    monkeypatch
):
    monkeypatch.setattr(
        documents,
        "save_upload_file",
        AsyncMock(return_value={
            "file_path": "fake_invoice.pdf",
            "original_filename": "invoice.pdf",
            "stored_filename": "stored_invoice.pdf",
            "extension": ".pdf",
            "content_type": "application/pdf",
            "file_size": 1024,
            "sha256": "b" * 64
        })
    )

    monkeypatch.setattr(
        documents,
        "validate_file_integrity",
        MagicMock()
    )

    enqueue_mock = MagicMock(
        side_effect=ConnectionError("Redis connection failed")
    )

    monkeypatch.setattr(
        documents.document_queue,
        "enqueue",
        enqueue_mock
    )

    response = client.post(
        "/api/v1/documents/upload",
        files=[
            (
                "files",
                (
                    "invoice.pdf",
                    b"fake pdf content",
                    "application/pdf"
                )
            )
        ]
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1

    uploaded_document = test_db.query(Document).first()

    assert uploaded_document is not None
    assert uploaded_document.status == DocumentStatus.FAILED

    assert "Redis connection failed" in uploaded_document.error_message

    enqueue_mock.assert_called_once()


def test_invalid_file_is_rejected_and_not_queued(
    client,
    test_db,
    monkeypatch
):
    saved_file = Path("fake_invoice.pdf")

    saved_file.write_bytes(b"invalid file")

    monkeypatch.setattr(
        documents,
        "save_upload_file",
        AsyncMock(return_value={
            "file_path": str(saved_file),
            "original_filename": "invoice.pdf",
            "stored_filename": "stored_invoice.pdf",
            "extension": ".pdf",
            "content_type": "application/pdf",
            "file_size": 12,
            "sha256": "c" * 64
        })
    )

    monkeypatch.setattr(
        documents,
        "validate_file_integrity",
        MagicMock(
            side_effect=ValueError("Invalid PDF file")
        )
    )

    enqueue_mock = MagicMock()

    monkeypatch.setattr(
        documents.document_queue,
        "enqueue",
        enqueue_mock
    )

    response = client.post(
        "/api/v1/documents/upload",
        files=[
            (
                "files",
                (
                    "invoice.pdf",
                    b"invalid file",
                    "application/pdf"
                )
            )
        ]
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1

    assert test_db.query(Document).count() == 0

    assert not saved_file.exists()

    enqueue_mock.assert_not_called()


def test_multiple_files_are_uploaded_and_queued(
    client,
    test_db,
    monkeypatch
):
    monkeypatch.setattr(
        documents,
        "save_upload_file",
        AsyncMock(side_effect=[
            {
                "file_path": "invoice1.pdf",
                "original_filename": "invoice1.pdf",
                "stored_filename": "stored1.pdf",
                "extension": ".pdf",
                "content_type": "application/pdf",
                "file_size": 1000,
                "sha256": "d" * 64
            },
            {
                "file_path": "invoice2.pdf",
                "original_filename": "invoice2.pdf",
                "stored_filename": "stored2.pdf",
                "extension": ".pdf",
                "content_type": "application/pdf",
                "file_size": 2000,
                "sha256": "e" * 64
            }
        ])
    )

    monkeypatch.setattr(
        documents,
        "validate_file_integrity",
        MagicMock()
    )

    enqueue_mock = MagicMock()

    monkeypatch.setattr(
        documents.document_queue,
        "enqueue",
        enqueue_mock
    )

    response = client.post(
        "/api/v1/documents/upload",
        files=[
            ("files", ("invoice1.pdf", b"pdf one", "application/pdf")),
            ("files", ("invoice2.pdf", b"pdf two", "application/pdf"))
        ]
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_files"] == 2
    assert data["successful"] == 2
    assert data["failed"] == 0

    assert test_db.query(Document).count() == 2

    assert enqueue_mock.call_count == 2

    documents_in_db = test_db.query(Document).all()

    assert all(
        document.status == DocumentStatus.QUEUED
        for document in documents_in_db
    )
