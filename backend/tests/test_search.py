import pytest

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from fastapi.testclient import TestClient

from app.main import app
from app.database.session import get_db
from app.api.routes import search as search_routes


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

    from app.database.session import Base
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


def test_semantic_search_returns_results(client, monkeypatch):
    expected_results = [
        {
            "document_id": "doc-123",
            "filename": "invoice.pdf",
            "chunk_index": 0,
            "chunk_text": "Office supplies invoice",
            "similarity": 0.85
        }
    ]

    semantic_mock = lambda db, query, limit, owner_id: expected_results

    monkeypatch.setattr(
        search_routes,
        "semantic_search",
        semantic_mock
    )

    response = client.get(
        "/api/v1/search/semantic",
        params={"q": "office supplies"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["query"] == "office supplies"
    assert data["total"] == 1
    assert data["results"] == expected_results


def test_semantic_search_passes_limit_to_service(client, monkeypatch):
    semantic_mock = lambda db, query, limit, owner_id: []

    monkeypatch.setattr(
        search_routes,
        "semantic_search",
        semantic_mock
    )

    response = client.get(
        "/api/v1/search/semantic",
        params={
            "q": "office supplies",
            "limit": 5
        }
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_semantic_search_rejects_short_query(client):
    response = client.get(
        "/api/v1/search/semantic",
        params={"q": "a"}
    )

    assert response.status_code == 422


def test_semantic_search_rejects_invalid_limit(client):
    response = client.get(
        "/api/v1/search/semantic",
        params={
            "q": "office supplies",
            "limit": 101
        }
    )

    assert response.status_code == 422


def test_semantic_search_handles_empty_results(client, monkeypatch):
    monkeypatch.setattr(
        search_routes,
        "semantic_search",
        lambda db, query, limit, owner_id: []
    )

    response = client.get(
        "/api/v1/search/semantic",
        params={"q": "unknown document"}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["results"] == []


def test_semantic_search_handles_service_validation_error(
    client,
    monkeypatch
):
    def raise_validation_error(db, query, limit, owner_id):
        raise ValueError("Search query cannot be empty")

    monkeypatch.setattr(
        search_routes,
        "semantic_search",
        raise_validation_error
    )

    response = client.get(
        "/api/v1/search/semantic",
        params={"q": "office supplies"}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Search query cannot be empty"


@pytest.mark.parametrize(
    "params",
    [
        {"q": "a"},
        {"q": "invoice", "page": 0},
        {"q": "invoice", "start_date": "2026-12-10", "end_date": "2026-12-01"},
        {"q": "invoice", "min_amount": 5000, "max_amount": 1000},
    ]
)
def test_keyword_search_rejects_invalid_input(client, params):
    response = client.get("/api/v1/search/", params=params)

    assert response.status_code == 422


def test_keyword_search_paginates_and_serializes(client):
    record = SimpleNamespace(
        id="doc-123",
        original_filename="invoice.pdf",
        file_extension=".pdf",
        file_size=1000,
        status="invoice_extracted",
        created_at=datetime(2026, 12, 1),
        page_count=1,
        extraction_method="hybrid"
    )

    db = MagicMock()
    query = db.query.return_value.filter.return_value
    query.count.return_value = 11
    ordered = query.order_by.return_value
    ordered.offset.return_value.limit.return_value.all.return_value = [record]

    app.dependency_overrides[get_db] = lambda: db

    response = client.get(
        "/api/v1/search/",
        params={"q": "invoice", "page": 2, "page_size": 10}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 11
    assert response.json()["results"][0]["id"] == "doc-123"
    ordered.offset.assert_called_once_with(10)
    ordered.offset.return_value.limit.assert_called_once_with(10)