# DocuMind — 5-Minute Recorded Walkthrough
**Target duration:** approximately 5 minutes  
**Recording style:** screen recording with spoken narration

## Before recording
- Start PostgreSQL and Redis.
- Start the FastAPI server.
- Start the RQ worker.
- Start the React frontend.
- Prepare one sample PDF invoice and, if possible, one spreadsheet invoice.
- Use a clean visitor session and ensure the sample files contain no real personal or confidential information.
- Close unrelated tabs and hide secrets, terminal environment variables, and private data.

## 0:00–0:30 — Introduction
**Show:** Application dashboard.

**Say:**
“Hello. This is DocuMind, an AI-powered document intelligence system developed for the document-processing assessment. It helps users upload business documents, extract invoice information, validate financial values, search document content, and compare information across documents. The application uses React, FastAPI, PostgreSQL with pgvector, and Redis with RQ for background processing.”

## 0:30–1:15 — Upload and processing
**Show:** Upload interface; select a sample PDF or image; show its status.

**Say:**
“Users can upload multiple supported document formats, including PDF, common image formats, Excel, and CSV. The backend validates uploads and sends time-consuming work to a Redis/RQ background queue. A separate worker processes the job, so the API does not need to perform the entire OCR and extraction workflow synchronously. The interface displays the document's processing status.”

## 1:15–2:10 — Extraction and validation
**Show:** Extracted invoice result and validation/review indicators.

**Say:**
“For digital PDFs, the system extracts text directly. For scanned documents and images, it uses OCR. It then extracts structured invoice fields such as supplier, invoice number, date, subtotal, tax, total, currency, and line items. Validation checks financial consistency and identifies cases that need manual review. Users can inspect and correct extracted values.”

## 2:10–2:55 — Duplicate detection and comparison
**Show:** Duplicate/review example, then document comparison screen.

**Say:**
“The system can flag potentially duplicated invoices. It also supports cross-document comparison, including PDF-to-PDF and PDF-to-Excel comparisons. This helps users review differences between invoice records instead of checking every value manually.”

## 2:55–3:45 — Search
**Show:** Keyword search and semantic search results.

**Say:**
“DocuMind supports keyword-based search and semantic search. For semantic search, document text is divided into chunks and converted into 384-dimensional embeddings using the all-MiniLM-L6-v2 sentence-transformer model. These vectors are stored in PostgreSQL using pgvector. Search results are scoped to the current visitor's documents.”

## 3:45–4:25 — Processing history and security
**Show:** Processing history, retry/reprocess action if a suitable failed sample is available; avoid deliberately breaking a production demo.

**Say:**
“The application tracks processing history and supports retrying eligible failed jobs. It also uses anonymous visitor sessions with JWT authentication. Documents are associated with an owner identifier, and backend queries enforce visitor-level access isolation.”

## 4:25–5:00 — Testing and conclusion
**Show:** README test result or terminal output showing the test suite; optionally show the GitHub repository.

**Say:**
“The latest backend test run completed with 130 passing tests, and the React frontend production build completed successfully. These results verify the tested application behavior. Extraction accuracy and production-scale performance still require a separate labeled benchmark, so I have not presented unmeasured accuracy or throughput figures. Thank you for watching.”

## Recording checklist
- Keep the video near five minutes.
- Use sample data only; do not show real invoices or personal information.
- Do not show `.env`, passwords, JWTs, API keys, or database credentials.
- Demonstrate only features that work in the current build.
- If a feature is slow, narrate what is happening rather than editing the result to imply a faster measured time.
- Upload the recording to a shareable location and test the link in a private/incognito browser.
