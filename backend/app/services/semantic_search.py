from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk
from app.models.document import Document
from app.services.embedding_service import (
    generate_query_embedding
)

def is_above_similarity_threshold(
    distance: float,
    min_similarity: float
) -> bool:
    similarity = 1 - distance
    return similarity >= min_similarity


def semantic_search(
    db: Session,
    query: str,
    limit: int = 10,
    min_similarity: float = 0.30,
    *,
    owner_id: str
) -> list[dict]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")

    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100")

    if not 0 <= min_similarity <= 1:
        raise ValueError(
            "min_similarity must be between 0 and 1"
        )

    query_embedding = generate_query_embedding(query)

    distance = DocumentChunk.embedding.cosine_distance(
        query_embedding
    ).label("distance")

    ranked = (
        db.query(
            DocumentChunk.document_id.label("document_id"),
            DocumentChunk.chunk_index.label("chunk_index"),
            DocumentChunk.chunk_text.label("chunk_text"),
            distance,
            func.row_number().over(
                partition_by=DocumentChunk.document_id,
                order_by=(distance, DocumentChunk.chunk_index)
            ).label("position")
        )
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(Document.owner_id == owner_id)
        .filter(DocumentChunk.embedding.isnot(None))
        .subquery()
    )

    results = (
        db.query(
            Document.id,
            Document.original_filename,
            ranked.c.chunk_index,
            ranked.c.chunk_text,
            ranked.c.distance
        )
        .join(ranked, Document.id == ranked.c.document_id)
        .filter(ranked.c.position == 1)
        .filter(
            ranked.c.distance <= 1 - min_similarity
        )
        .order_by(ranked.c.distance, Document.id)
        .limit(limit)
        .all()
    )

    response = []

    for document_id, filename, chunk_index, chunk_text, distance_value in results:
        response.append({
            "document_id": document_id,
            "filename": filename,
            "chunk_index": chunk_index,
            "chunk_text": chunk_text,
            "similarity": round(1 - float(distance_value), 4)
        })

    return response