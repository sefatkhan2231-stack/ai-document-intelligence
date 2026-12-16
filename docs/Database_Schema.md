# Database Schema Documentation

## 1. Overview

The project uses PostgreSQL 16 with the pgvector extension for storing document metadata, extracted text chunks, vector embeddings, and processing history.

The database contains three main tables:

- `documents`
- `document_chunks`
- `processing_attempts`

## 2. Database Tables

### 2.1 documents

Stores uploaded document metadata, processing state, extracted text, and structured extraction results.

| Column                | Data type    | Description                            |
| --------------------- | ------------ | -------------------------------------- |
| id                    | VARCHAR(36)  | Primary key                            |
| original_filename     | VARCHAR(255) | Original uploaded filename             |
| stored_filename       | VARCHAR(255) | Stored filename                        |
| file_extension        | VARCHAR(20)  | File extension                         |
| content_type          | VARCHAR(100) | MIME type                              |
| file_size             | INTEGER      | File size                              |
| sha256                | VARCHAR(64)  | File hash for duplicate identification |
| status                | VARCHAR(30)  | Processing status                      |
| error_message         | TEXT         | Processing error details               |
| processing_token      | VARCHAR(36)  | Processing ownership token             |
| processing_started_at | TIMESTAMPTZ  | Processing start time                  |
| processing_progress   | INTEGER      | Processing progress                    |
| processing_step       | VARCHAR(100) | Current processing step                |
| created_at            | TIMESTAMPTZ  | Creation timestamp                     |
| extracted_text        | TEXT         | Extracted document text                |
| page_count            | INTEGER      | Number of pages                        |
| extraction_method     | VARCHAR(50)  | Extraction method                      |
| extracted_at          | TIMESTAMPTZ  | Extraction timestamp                   |
| extracted_data        | JSON         | Structured extraction results          |
| owner_id              | VARCHAR(36)  | Document owner identifier              |

### 2.2 document_chunks

Stores text chunks and their vector embeddings for semantic search.

| Column      | Data type    | Description          |
| ----------- | ------------ | -------------------- |
| id          | VARCHAR(36)  | Primary key          |
| document_id | VARCHAR(36)  | Related document     |
| chunk_index | INTEGER      | Chunk position       |
| chunk_text  | TEXT         | Chunk content        |
| embedding   | VECTOR(384)  | Semantic embedding   |
| model_name  | VARCHAR(100) | Embedding model name |
| created_at  | TIMESTAMPTZ  | Creation timestamp   |

**Embedding configuration:**

- Model: `sentence-transformers/all-MiniLM-L6-v2`
- Dimensions: 384
- Chunk size: 200
- Overlap: 30
- Embeddings are normalized.

### 2.3 processing_attempts

Tracks individual document-processing attempts, durations, and errors.

| Column           | Data type   | Description                |
| ---------------- | ----------- | -------------------------- |
| id               | VARCHAR(36) | Primary key                |
| document_id      | VARCHAR(36) | Related document           |
| attempt_number   | INTEGER     | Attempt sequence           |
| processing_token | VARCHAR(36) | Processing ownership token |
| status           | VARCHAR(20) | Attempt status             |
| started_at       | TIMESTAMPTZ | Start timestamp            |
| completed_at     | TIMESTAMPTZ | Completion timestamp       |
| duration_ms      | INTEGER     | Processing duration        |
| error_message    | TEXT        | Error details              |
| created_at       | TIMESTAMPTZ | Creation timestamp         |

## 3. Relationships

- One document can have multiple text chunks.
- One document can have multiple processing attempts.
- Deleting a document cascades to its associated chunks and processing attempts.

## 4. Constraints and Indexes

**Primary keys**

- `document_chunks_pkey`
- `documents_pkey`
- `processing_attempts_pkey`

**Unique constraints**

- `uq_document_chunk_index`: `(document_id, chunk_index)`
- `uq_processing_attempt_document_number`: `(document_id, attempt_number)`

**Foreign keys**

- `document_chunks.document_id` references `documents.id`
- `processing_attempts.document_id` references `documents.id`

Both foreign keys use `ON DELETE CASCADE`.

**Indexes**

- `ix_document_chunks_document_id`
- `ix_documents_owner_id`
- `ix_documents_processing_token`
- `ix_documents_sha256`
- `ix_documents_status`
- `ix_processing_attempts_document_id`

## 5. Vector Search

The PostgreSQL `vector` extension is enabled. The system stores 384-dimensional embeddings in `document_chunks` to support semantic document search.

## 6. Schema Source

The complete PostgreSQL schema export is available in:

`docs/schema.sql`

It was generated using `pg_dump` against the project's PostgreSQL database.
