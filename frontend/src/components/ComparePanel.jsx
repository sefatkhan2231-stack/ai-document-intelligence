import {
  AlertCircle,
  CheckCircle2,
  GitCompareArrows,
  LoaderCircle,
  XCircle,
} from "lucide-react";
import { useMemo, useState } from "react";

import { compareInvoices } from "../services/api";

const eligibleStatuses = ["invoice_extracted", "review_required"];
const supportedExtensions = ["pdf", "xlsx", "xls"];

const getExtension = (document) =>
  (document.file_extension || "").toLowerCase().replace(".", "");

const isSupportedPair = (a, b) => {
  const extA = getExtension(a);
  const extB = getExtension(b);

  return (
    (extA === "pdf" && supportedExtensions.includes(extB)) ||
    (extB === "pdf" && supportedExtensions.includes(extA))
  );
};

const getErrorMessage = (error) =>
  error.response?.data?.detail ||
  error.message ||
  "Unable to compare these documents.";

const statusLabels = {
  matched: "Matched",
  mismatch: "Mismatch",
  not_verifiable: "Not verifiable",
  partially_verifiable: "Partially verifiable",
  different_invoices: "Different invoices",
  insufficient_information: "Insufficient information",
  invalid_comparison: "Invalid comparison",
};

function StatusIcon({ status }) {
  if (status === "matched") {
    return (
      <CheckCircle2 className="comparison-status-icon matched" size={17} />
    );
  }

  if (status === "mismatch") {
    return <XCircle className="comparison-status-icon mismatch" size={17} />;
  }

  return <AlertCircle className="comparison-status-icon warning" size={17} />;
}

function FieldComparison({ comparison }) {
  return (
    <div className="comparison-field">
      <div className="comparison-field-heading">
        <strong>{comparison.field.replaceAll("_", " ")}</strong>
        <span className={`comparison-status ${comparison.status}`}>
          <StatusIcon status={comparison.status} />
          {statusLabels[comparison.status] || comparison.status}
        </span>
      </div>

      {comparison.value_a !== undefined && (
        <div className="comparison-values">
          <div>
            <span>Document A</span>
            <strong>{comparison.value_a ?? "Not available"}</strong>
          </div>
          <div>
            <span>Document B</span>
            <strong>{comparison.value_b ?? "Not available"}</strong>
          </div>
        </div>
      )}

      {comparison.difference !== undefined &&
        comparison.difference !== null && (
          <p className="comparison-difference">
            Difference: {comparison.difference}
          </p>
        )}

      <p className="comparison-message">{comparison.message}</p>

      {comparison.items?.length > 0 && (
        <div className="comparison-line-items">
          {comparison.items.map((item) => (
            <div className="comparison-line-item" key={item.line_number}>
              <div className="comparison-line-heading">
                <strong>Line {item.line_number}</strong>
                <span className={`comparison-status ${item.status}`}>
                  {statusLabels[item.status] || item.status}
                </span>
              </div>

              {item.fields.map((field) => (
                <div className="comparison-line-field" key={field.field}>
                  <span>{field.field.replaceAll("_", " ")}</span>
                  <span>{field.value_a ?? "—"}</span>
                  <span>{field.value_b ?? "—"}</span>
                  <span className={`field-result ${field.status}`}>
                    {statusLabels[field.status] || field.status}
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function ComparePanel({ documents = [], loading = false }) {
  const [documentA, setDocumentA] = useState("");
  const [documentB, setDocumentB] = useState("");
  const [result, setResult] = useState(null);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState("");

  const eligibleDocuments = useMemo(
    () =>
      documents.filter(
        (document) =>
          eligibleStatuses.includes(document.status) &&
          supportedExtensions.includes(getExtension(document)),
      ),
    [documents],
  );

  const documentAData = eligibleDocuments.find(
    (document) => String(document.id) === documentA,
  );

  const documentBData = eligibleDocuments.find(
    (document) => String(document.id) === documentB,
  );

  const canCompare =
    documentAData &&
    documentBData &&
    documentA !== documentB &&
    isSupportedPair(documentAData, documentBData);

  const handleCompare = async (event) => {
    event.preventDefault();

    if (!canCompare || comparing) return;

    setComparing(true);
    setError("");
    setResult(null);

    try {
      const response = await compareInvoices(documentA, documentB);
      setResult(response.verification);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setComparing(false);
    }
  };

  return (
    <div className="comparison-panel">
      <div className="comparison-intro">
        <div>
          <h2>Compare Invoices</h2>
          <p>
            Compare two extracted invoices and identify differences in their
            information and line items.
          </p>
        </div>

        <div className="comparison-intro-icon">
          <GitCompareArrows size={22} />
        </div>
      </div>

      <form className="comparison-card" onSubmit={handleCompare}>
        <div className="comparison-card-heading">
          <h3>Select Documents</h3>
          <span>{eligibleDocuments.length} eligible documents</span>
        </div>

        {loading ? (
          <p className="comparison-hint">Loading documents...</p>
        ) : eligibleDocuments.length < 2 ? (
          <div className="comparison-empty">
            <AlertCircle size={20} />
            <div>
              <strong>Not enough eligible documents</strong>
              <p>
                You need at least two PDF or Excel documents with completed
                invoice extraction.
              </p>
            </div>
          </div>
        ) : (
          <>
            <div className="comparison-select-grid">
              <div className="comparison-select-field">
                <label htmlFor="document-a">Document A</label>
                <select
                  id="document-a"
                  value={documentA}
                  onChange={(event) => {
                    setDocumentA(event.target.value);
                    setResult(null);
                    setError("");
                  }}
                  required
                >
                  <option value="">Choose first document</option>
                  {eligibleDocuments.map((document) => (
                    <option
                      key={document.id}
                      value={document.id}
                      disabled={String(document.id) === documentB}
                    >
                      {document.original_filename} (
                      {getExtension(document).toUpperCase()})
                    </option>
                  ))}
                </select>
              </div>

              <div className="comparison-select-field">
                <label htmlFor="document-b">Document B</label>
                <select
                  id="document-b"
                  value={documentB}
                  onChange={(event) => {
                    setDocumentB(event.target.value);
                    setResult(null);
                    setError("");
                  }}
                  required
                >
                  <option value="">Choose second document</option>
                  {eligibleDocuments.map((document) => (
                    <option
                      key={document.id}
                      value={document.id}
                      disabled={String(document.id) === documentA}
                    >
                      {document.original_filename} (
                      {getExtension(document).toUpperCase()})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {documentAData &&
              documentBData &&
              !isSupportedPair(documentAData, documentBData) && (
                <p className="comparison-hint warning-text">
                  Only PDF-PDF and PDF-Excel comparisons are supported.
                </p>
              )}

            <button
              className="comparison-submit"
              type="submit"
              disabled={!canCompare || comparing}
            >
              {comparing ? (
                <>
                  <LoaderCircle className="spin" size={16} />
                  Comparing...
                </>
              ) : (
                <>
                  <GitCompareArrows size={16} />
                  Compare Documents
                </>
              )}
            </button>
          </>
        )}
      </form>

      {error && (
        <div className="comparison-error">
          <AlertCircle size={18} />
          <p>{error}</p>
        </div>
      )}

      {result && (
        <section className="comparison-results">
          <div className="comparison-result-header">
            <div>
              <h3>Comparison Results</h3>
              <p>{result.message}</p>
            </div>

            <span className={`comparison-overall-status ${result.status}`}>
              {statusLabels[result.status] || result.status}
            </span>
          </div>

          {result.documents && (
            <div className="comparison-document-names">
              <div>
                <span>Document A</span>
                <strong>{result.documents.document_a.filename}</strong>
                <small>
                  {result.documents.document_a.format?.toUpperCase()}
                </small>
              </div>
              <div>
                <span>Document B</span>
                <strong>{result.documents.document_b.filename}</strong>
                <small>
                  {result.documents.document_b.format?.toUpperCase()}
                </small>
              </div>
            </div>
          )}

          {result.summary && (
            <div className="comparison-summary-grid">
              <div className="comparison-summary-item">
                <span>Total checks</span>
                <strong>{result.summary.total_checks}</strong>
              </div>
              <div className="comparison-summary-item matched">
                <span>Matched</span>
                <strong>{result.summary.matched}</strong>
              </div>
              <div className="comparison-summary-item mismatch">
                <span>Mismatches</span>
                <strong>{result.summary.mismatches}</strong>
              </div>
              <div className="comparison-summary-item warning">
                <span>Not verifiable</span>
                <strong>{result.summary.not_verifiable}</strong>
              </div>
            </div>
          )}

          {result.requires_review && (
            <div className="comparison-review-notice">
              <AlertCircle size={18} />
              <p>This comparison requires manual review.</p>
            </div>
          )}

          {result.comparisons?.length > 0 ? (
            <div className="comparison-details-card">
              <h3>Field-by-field Results</h3>
              {result.comparisons.map((comparison) => (
                <FieldComparison
                  comparison={comparison}
                  key={comparison.field}
                />
              ))}
            </div>
          ) : (
            <div className="comparison-empty">
              <AlertCircle size={20} />
              <p>No field comparisons were available for this result.</p>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
