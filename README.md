# DocuMind — AI-Powered Document Intelligence System

**DocuMind** is a full-stack document intelligence platform that automates document processing, invoice information extraction, financial validation, duplicate detection, cross-document comparison, and semantic search.

Built with **FastAPI, React, PostgreSQL, pgvector, Redis, and AI-assisted extraction**, it combines OCR, background processing, structured data extraction, and vector search in one application.

## Key Features

- **Multi-format ingestion:** PDF, JPG, JPEG, PNG, TIFF, XLSX, XLS, and CSV.
- **Text extraction:** PyMuPDF for digital PDFs and Tesseract OCR for scanned documents and images.
- **Invoice extraction:** Supplier, customer, invoice number, date, currency, subtotal, tax, total, and line items.
- **AI-assisted extraction:** Rule-based extraction with optional Ollama integration.
- **Financial validation:** Identifies inconsistencies in invoice calculations.
- **Duplicate detection:** Flags potentially duplicated invoices.
- **Manual review:** Review and correct extracted invoice fields.
- **Cross-document comparison:** Compare PDF–PDF and PDF–Excel documents.
- **Background processing:** Redis and RQ for asynchronous document-processing jobs.
- **Processing history:** Track processing attempts and retry failed documents.
- **Keyword search:** Search document content and metadata.
- **Semantic search:** Sentence Transformer embeddings with PostgreSQL pgvector.
- **Visitor sessions:** Anonymous visitor authentication with JWT-based document ownership isolation.

## Technology Stack

| Layer                  | Technologies                  |
| ---------------------- | ----------------------------- |
| Frontend               | React, Vite, Tailwind CSS     |
| Backend                | Python, FastAPI               |
| Database               | PostgreSQL                    |
| Vector Search          | pgvector                      |
| Background Jobs        | Redis, RQ                     |
| PDF Processing         | PyMuPDF                       |
| OCR                    | Tesseract, Pytesseract        |
| Spreadsheet Processing | Pandas, OpenPyXL, xlrd        |
| Invoice Extraction     | Python rules, optional Ollama |
| Embeddings             | Sentence Transformers         |
| Testing                | Pytest, pytest-asyncio        |
| Containerization       | Docker Compose                |

## Architecture

```mermaid
flowchart TD
    A[React Frontend] --> B[FastAPI Backend]
    B --> C[Upload and Validation]
    C --> D[Redis / RQ Queue]
    D --> E[Background Worker]
    E --> F[Text Extraction and OCR]
    F --> G[Invoice Extraction]
    G --> H[Financial Validation]
    H --> I[Duplicate Detection]
    I --> J[(PostgreSQL)]
    J --> K[pgvector Embeddings]
    B --> L[Keyword and Semantic Search]
    L --> J
    B --> M[Document Comparison]
    M --> J
```

## Application Screenshots

### Dashboard

![DocuMind Dashboard](docs/screenshots/dashboard.png)

### Document Processing

![Document Processing](docs/screenshots/document-processing.png)

### Invoice Extraction

![Invoice Extraction](docs/screenshots/invoice-extraction.png)

### Semantic Search

![Semantic Search](docs/screenshots/semantic-search.png)

### Document Comparison

![Document Comparison](docs/screenshots/document-comparison.png)

## Document Processing Workflow

1. Upload documents through the React dashboard.
2. Validate uploaded files.
3. Submit processing jobs to Redis/RQ.
4. Extract text using PDF extraction or OCR.
5. Extract structured invoice information.
6. Validate financial values and identify potential duplicates.
7. Store extracted information and processing history in PostgreSQL.
8. Generate embeddings for semantic search.
9. Review, correct, compare, and search processed documents.

## Project Structure

```text
document-intelligence/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── workers/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── services/
│   │   └── ...
│   └── package.json
│
├── docker-compose.yml
└── README.md
```

_The directory tree is a simplified overview._

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js and npm
- Docker Desktop
- Git
- Tesseract OCR installed and available in PATH

### 1. Clone the repository

```bash
git clone https://github.com/sefatkhan2231-stack/ai-document-intelligence.git
cd ai-document-intelligence
```

### 2. Start PostgreSQL and Redis

```bash
docker compose up -d
```

### 3. Configure the backend

```bash
cd backend
python -m venv venv
```

Activate the virtual environment:

**Windows PowerShell**

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your local `.env` file using the required environment variables. Never commit secrets or production credentials.

### 4. Start the FastAPI server

```bash
uvicorn app.main:app --reload
```

API documentation:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 5. Start the background worker

Open another terminal:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python -m app.workers.run_worker
```

### 6. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend: http://localhost:5173

## Testing

Run the backend test suite:

```bash
cd backend
pytest tests -q
```

**Latest verified result:** 130 backend tests passed.

Build the frontend:

```bash
cd frontend
npm run build
```

**Latest verified result:** Production build successful.

## Security

- Anonymous visitor sessions use JWT authentication.
- Documents are associated with their visitor owner.
- Document access is scoped to the authenticated visitor.
- Sensitive environment variables must remain outside version control.

## Screenshots

Screenshots of the dashboard, document processing, invoice extraction, semantic search, and document comparison will be added here.

## Current Status

The core document-processing workflow, visitor authentication, document ownership isolation, and frontend production build have been implemented and tested.

This project is currently presented as a portfolio demonstration.

## Future Improvements

- Production deployment and monitoring.
- More robust extraction for complex invoice layouts.
- Improved OCR accuracy and multilingual document support.
- Advanced document analytics and reporting.
- Performance optimization for large document collections.

## Author

**Sefat Khan**

- GitHub: [sefatkhan2231-stack](https://github.com/sefatkhan2231-stack)
- Project: [AI Document Intelligence](https://github.com/sefatkhan2231-stack/ai-document-intelligence)

---

_Built to explore practical applications of AI, document processing, information extraction, and semantic search._
