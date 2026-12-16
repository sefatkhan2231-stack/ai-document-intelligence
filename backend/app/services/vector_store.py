
from sqlalchemy.orm import Session

from app.models.document_chunk import DocumentChunk
from app.services.text_chunker import chunk_text
from app.services.embedding_service import (
    generate_embeddings,
    MODEL_NAME,
    model
)


def store_document_chunks(
    db: Session,
    document_id: str,
    text: str
) -> int:

    chunks = chunk_text(
        text=text,
        tokenizer=model.tokenizer
    )

    # Generate embeddings before deleting existing chunks.
    # If embedding generation fails, the old index remains intact.
    embeddings = generate_embeddings(chunks)

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Chunk and embedding counts do not match"
        )

    # Remove previous chunks when reprocessing.
    db.query(DocumentChunk).filter(
        DocumentChunk.document_id == document_id
    ).delete(synchronize_session=False)

    if not chunks:
        db.flush()
        return 0

    records = []

    for index, (chunk, embedding) in enumerate(
        zip(chunks, embeddings)
    ):
        records.append(
            DocumentChunk(
                document_id=document_id,
                chunk_index=index,
                chunk_text=chunk,
                embedding=embedding,
                model_name=MODEL_NAME
            )
        )

    db.add_all(records)
    db.flush()

    return len(records)
