"""
Integration tests for semantic search on real PostgreSQL + pgvector.

Embeddings are built by hand, so each chunk's similarity to the query is known.
"""
import math
import uuid

import pytest

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services import semantic_search as search_service


OWNER_ID = "11111111-1111-4111-8111-111111111111"
OTHER_OWNER_ID = "22222222-2222-4222-8222-222222222222"


def vector(similarity: float) -> list[float]:
    """A unit vector whose cosine similarity to the query equals `similarity`."""
    return [similarity, math.sqrt(1 - similarity ** 2)] + [0.0] * 382


@pytest.fixture(autouse=True)
def fixed_query_embedding(monkeypatch):
    monkeypatch.setattr(
        search_service,
        "generate_query_embedding",
        lambda query: vector(1.0)
    )


def add_document(
    db,
    name: str,
    similarities: list[float],
    owner_id: str = OWNER_ID
) -> str:
    document = Document(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        original_filename=name,
        stored_filename=name,
        file_extension=".pdf",
        file_size=100,
        sha256=uuid.uuid4().hex * 2
    )
    db.add(document)
    db.flush()  # the document must exist before its chunks

    for index, similarity in enumerate(similarities):
        db.add(DocumentChunk(
            document_id=document.id,
            chunk_index=index,
            chunk_text=f"{name} chunk {index}",
            embedding=vector(similarity)
        ))

    db.flush()
    return document.id


@pytest.fixture
def documents(postgres_db):
    return {
        "strong": add_document(postgres_db, "strong.pdf", [0.50, 0.95, 0.90]),
        "medium": add_document(postgres_db, "medium.pdf", [0.60]),
        "weak": add_document(postgres_db, "weak.pdf", [0.10, 0.20]),
    }


def search(db, documents, **options):
    """Run the search and keep only this test's documents."""
    options.setdefault("limit", 100)
    options.setdefault("owner_id", OWNER_ID)
    results = search_service.semantic_search(db, "office supplies", **options)
    return [r for r in results if r["document_id"] in documents.values()]


def test_each_document_appears_once_with_its_best_chunk(
    postgres_db, documents
):
    results = search(postgres_db, documents, min_similarity=0.0)

    assert [r["filename"] for r in results] == [
        "strong.pdf", "medium.pdf", "weak.pdf"
    ]
    assert [r["chunk_index"] for r in results] == [1, 0, 1]
    assert [r["similarity"] for r in results] == pytest.approx(
        [0.95, 0.60, 0.20], abs=0.001
    )


def test_results_below_the_threshold_are_excluded(postgres_db, documents):
    results = search(postgres_db, documents, min_similarity=0.30)

    assert [r["filename"] for r in results] == ["strong.pdf", "medium.pdf"]


def test_limit_counts_documents_not_chunks(postgres_db, documents):
    results = search_service.semantic_search(
        postgres_db, "office supplies",
        limit=2, min_similarity=0.0, owner_id=OWNER_ID
    )

    assert len(results) == 2
    assert len({r["document_id"] for r in results}) == 2

def test_other_visitors_chunks_are_never_returned(postgres_db, documents):
    other_id = add_document(
        postgres_db, "private.pdf", [0.99], owner_id=OTHER_OWNER_ID
    )

    results = search_service.semantic_search(
        postgres_db, "office supplies",
        limit=100, min_similarity=0.0, owner_id=OWNER_ID
    )

    assert other_id not in {r["document_id"] for r in results}


def test_postgres_fixture_uses_test_database(postgres_db):
    from sqlalchemy import text

    database_name = postgres_db.execute(
        text("SELECT current_database()")
    ).scalar_one()

    assert database_name == "document_intelligence_test"