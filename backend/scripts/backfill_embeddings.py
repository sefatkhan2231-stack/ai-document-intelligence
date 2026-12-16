
from app.database.session import SessionLocal
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.vector_store import store_document_chunks


def main():
    db = SessionLocal()

    indexed = 0
    skipped = 0
    failed = 0

    try:
        documents = (
            db.query(Document)
            .filter(
                Document.extracted_text.isnot(None),
                Document.extracted_text != ""
            )
            .all()
        )

        print(f"Found {len(documents)} documents with extracted text.")

        for document in documents:
            try:
                existing_chunks = (
                    db.query(DocumentChunk)
                    .filter(
                        DocumentChunk.document_id == document.id
                    )
                    .count()
                )

                if existing_chunks > 0:
                    skipped += 1
                    continue

                chunk_count = store_document_chunks(
                    db=db,
                    document_id=document.id,
                    text=document.extracted_text
                )

                db.commit()

                if chunk_count > 0:
                    indexed += 1
                    print(
                        f"Indexed: {document.original_filename} "
                        f"({chunk_count} chunks)"
                    )
                else:
                    skipped += 1
                    print(
                        f"Skipped empty text: "
                        f"{document.original_filename}"
                    )

            except Exception as exc:
                db.rollback()
                failed += 1
                print(
                    f"Failed: {document.original_filename}: {exc}"
                )

        print("\nBackfill summary")
        print(f"Successfully indexed: {indexed}")
        print(f"Skipped: {skipped}")
        print(f"Failed: {failed}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
