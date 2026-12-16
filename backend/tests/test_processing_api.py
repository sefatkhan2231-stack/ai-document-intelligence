from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.session import Base, get_db
from app.models.document import Document, DocumentStatus
from app.api.routes import extraction, invoices


@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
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


@pytest.fixture
def document(test_db, test_visitor):
    doc = Document(
        owner_id=test_visitor,
        original_filename="invoice.pdf",
        stored_filename="stored_invoice.pdf",
        file_extension=".pdf",
        content_type="application/pdf",
        file_size=1024,
        sha256="a" * 64,
        status=DocumentStatus.UPLOADED
    )

    test_db.add(doc)
    test_db.commit()
    test_db.refresh(doc)

    return doc


# -------------------------
# Document extraction API
# -------------------------

def test_extraction_success(
    client,
    document,
    monkeypatch,
    tmp_path
):
    upload_dir = tmp_path
    stored_file = upload_dir / document.stored_filename
    stored_file.write_bytes(b"fake pdf")

    monkeypatch.setattr(
        extraction.settings,
        "UPLOAD_DIR",
        str(upload_dir)
    )

    monkeypatch.setattr(
        extraction,
        "extract_document",
        MagicMock(return_value={
            "text": "Supplier: ABC Corporation. Total: 5250.",
            "total_pages": 2,
            "extraction_method": "pymupdf",
            "document_type": "invoice"
        })
    )

    response = client.post(
        f"/api/v1/extraction/{document.id}/process"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["document_id"] == document.id
    assert data["page_count"] == 2
    assert data["text_length"] > 0

    assert document.status == DocumentStatus.PROCESSED
    assert document.extracted_text.startswith("Supplier:")
    assert document.extraction_method == "pymupdf"


def test_extraction_document_not_found(client):
    response = client.post(
        "/api/v1/extraction/nonexistent/process"
    )

    assert response.status_code == 404


def test_extraction_rejects_already_processing(
    client,
    document
):
    document.status = DocumentStatus.PROCESSING
    # This endpoint checks status before accessing the file.
    response = client.post(
        f"/api/v1/extraction/{document.id}/process"
    )

    assert response.status_code == 409


def test_extraction_failure_marks_document_failed(
    client,
    document,
    monkeypatch,
    tmp_path
):
    stored_file = tmp_path / document.stored_filename
    stored_file.write_bytes(b"fake pdf")

    monkeypatch.setattr(
        extraction.settings,
        "UPLOAD_DIR",
        str(tmp_path)
    )

    monkeypatch.setattr(
        extraction,
        "extract_document",
        MagicMock(side_effect=ValueError("Extraction failed"))
    )

    response = client.post(
        f"/api/v1/extraction/{document.id}/process"
    )

    assert response.status_code == 500

    assert document.status == DocumentStatus.FAILED
    assert "Extraction failed" in document.error_message


# -------------------------
# Invoice extraction API
# -------------------------

def test_invoice_extraction_success(
    client,
    document,
    monkeypatch
):
    document.extracted_text = (
        "Supplier: ABC Corporation. Invoice: INV-1001. Total: 5250."
    )
    document.status = DocumentStatus.PROCESSED

    invoice = MagicMock()
    invoice.model_dump.return_value = {
        "supplier_name": "ABC Corporation",
        "invoice_number": "INV-1001",
        "total": "5250",
        "requires_review": False
    }
    invoice.requires_review = False

    monkeypatch.setattr(
        invoices,
        "extract_invoice",
        AsyncMock(return_value=invoice)
    )

    monkeypatch.setattr(
        invoices,
        "validate_invoice_financials",
        MagicMock(return_value={
            "requires_review": False,
            "issues": []
        })
    )

    monkeypatch.setattr(
        invoices,
        "detect_duplicate_invoice",
        MagicMock(return_value={
            "requires_review": False,
            "is_duplicate": False
        })
    )

    response = client.post(
        f"/api/v1/invoices/{document.id}/extract"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True
    assert data["status"] == DocumentStatus.INVOICE_EXTRACTED
    assert data["invoice"]["invoice_number"] == "INV-1001"

    assert document.status == DocumentStatus.INVOICE_EXTRACTED
    assert document.extracted_data is not None


def test_invoice_extraction_document_not_found(client):
    response = client.post(
        "/api/v1/invoices/nonexistent/extract"
    )

    assert response.status_code == 404


def test_invoice_extraction_requires_extracted_text(
    client,
    document
):
    response = client.post(
        f"/api/v1/invoices/{document.id}/extract"
    )

    assert response.status_code == 409


def test_invoice_extraction_failure_returns_500(
    client,
    document,
    monkeypatch
):
    document.extracted_text = "Some invoice text"

    monkeypatch.setattr(
        invoices,
        "extract_invoice",
        AsyncMock(side_effect=ValueError("Invoice extraction failed"))
    )

    response = client.post(
        f"/api/v1/invoices/{document.id}/extract"
    )

    assert response.status_code == 500
    assert "Invoice extraction failed" in response.json()["detail"]


# -------------------------
# Visitor isolation
# -------------------------

OTHER_VISITOR_ID = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def other_document(test_db, document):
    document.owner_id = OTHER_VISITOR_ID
    test_db.commit()

    return document


@pytest.mark.parametrize(
    "method, url, body",
    [
        ("GET", "/api/v1/documents/{id}", None),
        ("GET", "/api/v1/documents/{id}/history", None),
        ("POST", "/api/v1/documents/{id}/reprocess", None),
        ("POST", "/api/v1/extraction/{id}/process", None),
        ("GET", "/api/v1/extraction/{id}/text", None),
        ("POST", "/api/v1/invoices/{id}/extract", None),
        ("GET", "/api/v1/invoices/{id}/result", None),
        ("PATCH", "/api/v1/invoices/{id}/corrections", {}),
    ]
)
def test_other_visitors_document_is_hidden(
    client,
    other_document,
    method,
    url,
    body
):
    response = client.request(
        method,
        url.format(id=other_document.id),
        json=body
    )

    assert response.status_code == 404


def test_compare_rejects_other_visitors_document(
    client,
    other_document
):
    response = client.post(
        "/api/v1/invoices/compare",
        json={
            "document_id_a": other_document.id,
            "document_id_b": other_document.id
        }
    )

    assert response.status_code == 404


def test_list_and_search_exclude_other_visitors_documents(
    client,
    other_document
):
    listed = client.get("/api/v1/documents/")
    found = client.get("/api/v1/search/", params={"q": "invoice"})

    assert listed.status_code == 200
    assert listed.json() == []
    assert found.status_code == 200
    assert found.json()["total"] == 0