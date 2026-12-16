# AI-Powered Document Intelligence System

An AI-powered document processing platform built with **FastAPI, PostgreSQL, pgvector, Redis, RQ, and React**. It extracts information from business documents, identifies invoice data, validates financial values, detects duplicate invoices, compares information across documents, and supports keyword and semantic search.

## 1. Project Overview

The system helps organizations process invoices and other business documents through an automated pipeline.

Users can upload documents, extract text using digital PDF extraction or OCR, identify invoice information, review validation results, correct extracted data, and search across processed documents.

### Key Features

- **Multi-format document ingestion:** PDF, JPG, JPEG, PNG, TIFF, XLSX, XLS, and CSV.
- **Text extraction:** PyMuPDF for digital PDFs and Tesseract OCR for scanned documents and images.
- **Invoice information extraction:** Supplier, customer, invoice number, date, currency, subtotal, tax, total, and line items.
- **AI-assisted extraction:** Rule-based extraction with optional Ollama integration.
- **Financial validation:** Checks invoice calculations and identifies inconsistencies.
- **Duplicate detection:** Identifies potentially duplicated invoices.
- **Manual review and correction:** Allows users to review and correct extracted invoice information.
- **Cross-document comparison:** Compares invoice information across PDF–PDF and PDF–Excel documents.
- **Background processing:** Redis and RQ handle asynchronous document-processing jobs.
- **Processing history:** Tracks processing attempts and supports retrying failed documents.
- **Keyword search:** Searches document content and metadata.
- **Semantic search:** Uses sentence-transformer embeddings and PostgreSQL pgvector.
- **Web dashboard:** React interface for document uploads, review, search, and processing activity.

## 2. Technology Stack

| Layer                  | Technologies                  |
| ---------------------- | ----------------------------- |
| Frontend               | React, Vite, Tailwind CSS     |
| Backend                | Python, FastAPI               |
| Database               | PostgreSQL                    |
| Vector Search          | pgvector                      |
| Background Jobs        | Redis, RQ                     |
| PDF Extraction         | PyMuPDF                       |
| OCR                    | Tesseract, Pytesseract        |
| Image Processing       | Pillow                        |
| Spreadsheet Processing | Pandas, OpenPyXL, xlrd        |
| Invoice Extraction     | Python rules, optional Ollama |
| Embeddings             | Sentence Transformers         |
| Testing                | Pytest, pytest-asyncio        |
| Containerization       | Docker Compose                |

## 3. Architecture

```mermaid
flowchart TD
    A[React Frontend] --> B[FastAPI Backend]
    B --> C[Document Upload and Validation]
    C --> D[Redis / RQ Queue]
    D --> E[Background Document Worker]
    E --> F[Text Extraction / OCR]
    F --> G[Invoice Information Extraction]
    G --> H[Financial Validation]
    H --> I[Duplicate Detection]
    I --> J[PostgreSQL Database]
    J --> K[pgvector Embeddings]
    B --> L[Keyword and Semantic Search]
    L --> J
    B --> M[Cross-Document Comparison]
    M --> J
```

### Processing Workflow

1. A user uploads one or more documents.
2. The backend validates the uploaded files.
3. Processing jobs are added to the Redis/RQ queue.
4. A background worker extracts document text.
5. Invoice fields and line items are extracted.
6. Financial validation and duplicate checks are performed.
7. Extracted information and processing history are stored in PostgreSQL.
8. Document chunks and embeddings support semantic search.
9. Users can review results, correct extracted fields, compare documents, and search their documents.

## 4. Project Structure

```text
document-intelligence/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │

cd backend
python -m app.workers.run_worker
```
