import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock3,
  History,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import { Fragment, useMemo, useState } from "react";

import { getProcessingHistory, reprocessDocument } from "../services/api";
import { getErrorMessage } from "../utils/errors";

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

const IN_PROGRESS = ["uploaded", "queued", "processing"];
const COMPLETED = ["invoice_extracted", "review_required", "processed"];

const FILTERS = [
  { id: "all", label: "All" },
  { id: "progress", label: "In progress" },
  { id: "completed", label: "Completed" },
  { id: "failed", label: "Failed" },
];

function matchesFilter(doc, filter) {
  if (filter === "progress") return IN_PROGRESS.includes(doc.status);
  if (filter === "completed") return COMPLETED.includes(doc.status);
  if (filter === "failed") return doc.status === "failed";
  return true;
}

function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function formatDuration(value) {
  if (value === null || value === undefined) return "—";

  if (value < 1000) return `${value} ms`;

  return `${(value / 1000).toFixed(2)} sec`;
}

function ActivityPanel({ documents, loading, onRefresh }) {
  const [filter, setFilter] = useState("all");
  const [retryingId, setRetryingId] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const [expandedId, setExpandedId] = useState(null);
  const [historyByDocument, setHistoryByDocument] = useState({});
  const [historyLoadingId, setHistoryLoadingId] = useState(null);
  const [historyErrors, setHistoryErrors] = useState({});

  const counts = useMemo(
    () => ({
      all: documents.length,
      progress: documents.filter((d) => matchesFilter(d, "progress")).length,
      completed: documents.filter((d) => matchesFilter(d, "completed")).length,
      failed: documents.filter((d) => matchesFilter(d, "failed")).length,
    }),
    [documents],
  );

  const visible = useMemo(
    () => documents.filter((doc) => matchesFilter(doc, filter)),
    [documents, filter],
  );

  const toggleHistory = async (documentId) => {
    if (expandedId === documentId) {
      setExpandedId(null);
      return;
    }

    setExpandedId(documentId);

    if (historyByDocument[documentId]) return;

    try {
      setHistoryLoadingId(documentId);

      setHistoryErrors((previous) => ({
        ...previous,
        [documentId]: null,
      }));

      const history = await getProcessingHistory(documentId);

      setHistoryByDocument((previous) => ({
        ...previous,
        [documentId]: history,
      }));
    } catch (err) {
      setHistoryErrors((previous) => ({
        ...previous,
        [documentId]: getErrorMessage(
          err,
          "Unable to load processing history.",
        ),
      }));
    } finally {
      setHistoryLoadingId(null);
    }
  };

  const handleRetry = async (doc) => {
    if (retryingId) return;

    try {
      setRetryingId(doc.id);
      setFeedback(null);

      const response = await reprocessDocument(doc.id);

      setFeedback({
        type: "success",
        message:
          response.message ||
          `"${doc.original_filename}" was queued for reprocessing.`,
      });

      // The next attempt will have a new history entry.
      setHistoryByDocument((previous) => {
        const updated = { ...previous };
        delete updated[doc.id];
        return updated;
      });

      await onRefresh?.({ silent: true });
    } catch (err) {
      setFeedback({
        type: "error",
        message: getErrorMessage(err, "Unable to retry this document."),
      });
    } finally {
      setRetryingId(null);
      onRefresh?.({ silent: true });
    }
  };

  return (
    <section className="activity-card processing-activity">
      <div className="section-heading">
        <div>
          <h2>Processing activity</h2>
          <p>
            Track document jobs, inspect processing attempts, and retry failed
            documents.
          </p>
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

      <div className="activity-summary">
        <div className="activity-summary-item">
          <Clock3 size={18} />
          <div>
            <strong>{counts.progress}</strong>
            <span>In progress</span>
          </div>
        </div>

        <div className="activity-summary-item completed">
          <CheckCircle2 size={18} />
          <div>
            <strong>{counts.completed}</strong>
            <span>Completed</span>
          </div>
        </div>

        <div className="activity-summary-item failed">
          <AlertCircle size={18} />
          <div>
            <strong>{counts.failed}</strong>
            <span>Failed</span>
          </div>
        </div>
      </div>

      <div className="activity-tabs" role="tablist">
        {FILTERS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={filter === item.id}
            className={filter === item.id ? "active" : ""}
            onClick={() => setFilter(item.id)}
          >
            {item.label}
            <span>{counts[item.id]}</span>
          </button>
        ))}
      </div>

      {feedback && (
        <div
          className={`activity-feedback ${feedback.type}`}
          role={feedback.type === "error" ? "alert" : "status"}
        >
          {feedback.message}
        </div>
      )}

      <div className="table-wrapper">
        <table className="activity-table">
          <thead>
            <tr>
              <th>DOCUMENT</th>
              <th>STATUS</th>
              <th>STEP</th>
              <th>UPLOADED</th>
              <th>ERROR</th>
              <th>ACTION</th>
            </tr>
          </thead>

          <tbody>
            {loading && documents.length === 0 ? (
              <tr>
                <td colSpan="6" className="empty-state">
                  Loading activity...
                </td>
              </tr>
            ) : visible.length === 0 ? (
              <tr>
                <td colSpan="6" className="empty-state">
                  <strong>No jobs to show</strong>
                  <span>
                    {filter === "all"
                      ? "Uploaded documents will appear here."
                      : "No documents match this filter."}
                  </span>
                </td>
              </tr>
            ) : (
              visible.map((doc) => {
                const isFailed = doc.status === "failed";

                const percentage = COMPLETED.includes(doc.status)
                  ? 100
                  : Math.min(doc.processing_progress || 0, isFailed ? 99 : 100);

                const isExpanded = expandedId === doc.id;

                return (
                  <Fragment key={doc.id}>
                    <tr>
                      <td>
                        <div className="document-name">
                          <strong>{doc.original_filename}</strong>
                          <span>
                            {doc.file_extension?.toUpperCase() || "FILE"}
                          </span>
                        </div>
                      </td>

                      <td>
                        <span className={`status-badge ${doc.status}`}>
                          <span className="status-dot" />
                          {statusLabels[doc.status] || doc.status}
                        </span>
                      </td>

                      <td>
                        <div
                          className={`document-progress ${
                            isFailed ? "failed" : ""
                          }`}
                        >
                          <div className="document-progress-info">
                            <span>
                              {isFailed
                                ? doc.processing_step || "Processing failed"
                                : COMPLETED.includes(doc.status)
                                  ? "Completed"
                                  : doc.processing_step ||
                                    "Waiting for processing"}
                            </span>
                            <strong>{percentage}%</strong>
                          </div>

                          <div
                            className="document-progress-track"
                            role="progressbar"
                            aria-label={`Processing ${doc.original_filename}`}
                            aria-valuemin={0}
                            aria-valuemax={100}
                            aria-valuenow={percentage}
                          >
                            <div
                              className="document-progress-fill"
                              style={{ width: `${percentage}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      <td>{formatDate(doc.created_at)}</td>

                      <td>
                        {doc.error_message ? (
                          <span
                            className="activity-error"
                            title={doc.error_message}
                          >
                            {doc.error_message}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>

                      <td>
                        <div className="activity-actions">
                          {isFailed && (
                            <button
                              type="button"
                              className="retry-button"
                              onClick={() => handleRetry(doc)}
                              disabled={retryingId !== null}
                            >
                              <RotateCcw
                                size={14}
                                className={retryingId === doc.id ? "spin" : ""}
                              />
                              {retryingId === doc.id ? "Retrying..." : "Retry"}
                            </button>
                          )}

                          <button
                            type="button"
                            className="history-button"
                            onClick={() => toggleHistory(doc.id)}
                            aria-expanded={isExpanded}
                          >
                            <History size={14} />
                            History
                            {isExpanded ? (
                              <ChevronDown size={14} />
                            ) : (
                              <ChevronRight size={14} />
                            )}
                          </button>
                        </div>
                      </td>
                    </tr>

                    {isExpanded && (
                      <tr className="history-row">
                        <td colSpan="6">
                          <div className="history-content">
                            <h3>
                              <History size={16} />
                              Processing history
                            </h3>

                            {historyLoadingId === doc.id ? (
                              <p className="history-message">
                                Loading processing history...
                              </p>
                            ) : historyErrors[doc.id] ? (
                              <p className="history-error">
                                {historyErrors[doc.id]}
                              </p>
                            ) : historyByDocument[doc.id]?.length ? (
                              <div className="attempt-list">
                                {historyByDocument[doc.id].map((attempt) => (
                                  <div
                                    className="attempt-item"
                                    key={attempt.id}
                                  >
                                    <div className="attempt-heading">
                                      <strong>
                                        Attempt #{attempt.attempt_number}
                                      </strong>

                                      <span
                                        className={`attempt-status ${attempt.status}`}
                                      >
                                        {attempt.status}
                                      </span>
                                    </div>

                                    <div className="attempt-meta">
                                      <span>
                                        Started:{" "}
                                        {formatDate(attempt.started_at)}
                                      </span>
                                      <span>
                                        Completed:{" "}
                                        {formatDate(attempt.completed_at)}
                                      </span>
                                      <span>
                                        Duration:{" "}
                                        {formatDuration(attempt.duration_ms)}
                                      </span>
                                    </div>

                                    {attempt.error_message && (
                                      <p className="attempt-error">
                                        {attempt.error_message}
                                      </p>
                                    )}
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <p className="history-message">
                                No processing attempts recorded yet.
                              </p>
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="table-footer">
        <span>Showing {visible.length} of up to 100 recent documents</span>
      </div>
    </section>
  );
}

export default ActivityPanel;
