import { FileText, RefreshCw, Search } from "lucide-react";
import { useMemo, useState } from "react";

const statusLabels = {
  uploaded: "Uploaded",
  queued: "Queued",
  processing: "Processing",
  text_extracted: "Text extracted",
  processed: "Processed",
  invoice_extracted: "Invoice extracted",
  review_required: "Review required",
  failed: "Failed",
};

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function formatFileSize(bytes) {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function DocumentsPanel({
  documents,
  loading,
  error,
  onRefresh,
  onOpenDocument,
}) {
  const [query, setQuery] = useState("");

  const filteredDocuments = useMemo(() => {
    const normalized = query.trim().toLowerCase();

    if (!normalized) return documents;

    return documents.filter((doc) =>
      [doc.original_filename, doc.status, doc.file_extension].some((value) =>
        String(value || "")
          .toLowerCase()
          .includes(normalized),
      ),
    );
  }, [documents, query]);

  return (
    <section className="activity-card">
      <div className="section-heading">
        <div>
          <h2>All documents</h2>
          <p>Browse uploaded files and inspect extracted invoices.</p>
        </div>

        <button
          type="button"
          className="refresh-button"
          onClick={() => onRefresh?.()}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? "spin" : ""} />
          Refresh
        </button>
      </div>

      <div className="search-input-wrapper">
        <Search size={18} />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Filter by filename or status..."
          aria-label="Filter documents"
        />
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="table-footer">
        <span>
          {filteredDocuments.length} of {documents.length} documents
        </span>
      </div>

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>DOCUMENT</th>
              <th>FILE SIZE</th>
              <th>STATUS</th>
              <th>UPLOADED</th>
              <th>ACTION</th>
            </tr>
          </thead>

          <tbody>
            {loading && documents.length === 0 ? (
              <tr>
                <td colSpan="5" className="empty-state">
                  Loading documents...
                </td>
              </tr>
            ) : filteredDocuments.length === 0 ? (
              <tr>
                <td colSpan="5" className="empty-state">
                  <FileText size={26} />
                  <strong>
                    {documents.length === 0
                      ? "No documents uploaded yet"
                      : "No matching documents"}
                  </strong>
                  <span>
                    {documents.length === 0
                      ? "Upload documents from the Overview page."
                      : "Try a different search term."}
                  </span>
                </td>
              </tr>
            ) : (
              filteredDocuments.map((doc) => {
                const canReview = [
                  "invoice_extracted",
                  "review_required",
                ].includes(doc.status);

                return (
                  <tr key={doc.id}>
                    <td>
                      <div className="document-cell">
                        <div className="file-icon">
                          <FileText size={19} />
                        </div>
                        <div className="document-name">
                          <strong>{doc.original_filename}</strong>
                          <span>
                            {doc.file_extension?.toUpperCase() || "FILE"}
                          </span>
                        </div>
                      </div>
                    </td>

                    <td>{formatFileSize(doc.file_size)}</td>

                    <td>
                      <span
                        className={`status-badge ${
                          doc.error_message ? "failed" : doc.status
                        }`}
                      >
                        <span className="status-dot" />
                        {doc.error_message
                          ? "Failed"
                          : statusLabels[doc.status] || doc.status}
                      </span>
                    </td>

                    <td>{formatDate(doc.created_at)}</td>

                    <td>
                      {canReview ? (
                        <button
                          type="button"
                          className="history-button"
                          onClick={() => onOpenDocument?.(doc)}
                        >
                          Review invoice
                        </button>
                      ) : (
                        <span className="text-muted">Not available</span>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default DocumentsPanel;
