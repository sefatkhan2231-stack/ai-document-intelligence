import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Copy,
  FileText,
  LoaderCircle,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { correctInvoice, getInvoiceResult } from "../services/api";
import { getErrorMessage } from "../utils/errors";

const editableFields = [
  { key: "invoice_number", label: "Invoice number", type: "text" },
  { key: "invoice_date", label: "Invoice date", type: "date" },
  { key: "supplier_name", label: "Supplier", type: "text" },
  { key: "customer_name", label: "Customer", type: "text" },
  { key: "subtotal", label: "Subtotal", type: "number" },
  { key: "tax", label: "Tax", type: "number" },
  { key: "total", label: "Total", type: "number" },
  { key: "currency", label: "Currency", type: "text" },
];

function DocumentDetails({ documentId, onBack }) {
  const [result, setResult] = useState(null);
  const [formData, setFormData] = useState({});
  const [lineItems, setLineItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Loads (or silently reloads) the invoice result. The first load relies on
  // loading=true as the initial state, so nothing is set synchronously here.
  const loadResult = useCallback(
    async ({ silent = false } = {}) => {
      try {
        const data = await getInvoiceResult(documentId);

        setResult(data);
        setFormData(data.invoice || {});
        setLineItems(data.invoice?.line_items || []);
        setError("");
      } catch (err) {
        setError(getErrorMessage(err, "Unable to load invoice details."));
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [documentId],
  );

  useEffect(() => {
    // Fetch-on-mount: state is only set after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadResult();
  }, [loadResult]);

  const invoice = result?.invoice;
  const validation = result?.validation;
  const duplicate = result?.duplicate_detection;
  const correctedFields = invoice?.manually_corrected_fields || [];

  const handleFieldChange = (key, value) => {
    setFormData((previous) => ({
      ...previous,
      [key]: value,
    }));
    setSuccess("");
  };

  const handleLineItemChange = (index, key, value) => {
    setLineItems((previous) =>
      previous.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [key]: value } : item,
      ),
    );
    setSuccess("");
  };

  const handleAddLineItem = () => {
    setLineItems((previous) => [
      ...previous,
      { description: "", quantity: "", unit_price: "", amount: "" },
    ]);
    setSuccess("");
  };

  const handleRemoveLineItem = (index) => {
    setLineItems((previous) =>
      previous.filter((_, itemIndex) => itemIndex !== index),
    );
    setSuccess("");
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      setError("");
      setSuccess("");

      const corrections = {};

      const normalize = (value) =>
        value === undefined || value === null || value === ""
          ? null
          : String(value);

      // Include only invoice fields that changed.
      editableFields.forEach(({ key }) => {
        if (normalize(formData[key]) !== normalize(invoice?.[key])) {
          corrections[key] = formData[key] || null;
        }
      });

      // Include line items only if at least one value changed.
      const originalItems = invoice?.line_items || [];

      const normalizedOriginal = originalItems.map((item) => ({
        description: normalize(item.description),
        quantity: normalize(item.quantity),
        unit_price: normalize(item.unit_price),
        amount: normalize(item.amount),
      }));

      const normalizedCurrent = lineItems.map((item) => ({
        description: normalize(item.description),
        quantity: normalize(item.quantity),
        unit_price: normalize(item.unit_price),
        amount: normalize(item.amount),
      }));

      if (
        JSON.stringify(normalizedCurrent) !== JSON.stringify(normalizedOriginal)
      ) {
        corrections.line_items = lineItems.map((item) => ({
          description: item.description || null,
          quantity: item.quantity || null,
          unit_price: item.unit_price || null,
          amount: item.amount || null,
        }));
      }

      // Avoid unnecessary API requests.
      if (Object.keys(corrections).length === 0) {
        setSuccess("No changes to save.");
        return;
      }

      await correctInvoice(documentId, corrections);
      await loadResult({ silent: true });
      setSuccess("Corrections saved and validation updated.");
    } catch (err) {
      setError(getErrorMessage(err, "Unable to save corrections."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="details-loading">
        <LoaderCircle className="spin" size={25} />
        <p>Loading invoice details...</p>
      </div>
    );
  }

  if (error && !result) {
    return (
      <section className="details-container">
        <button className="back-button" onClick={onBack}>
          <ArrowLeft size={17} /> Back to documents
        </button>

        <div className="error-banner">
          <AlertCircle size={19} />
          <p>{error}</p>
        </div>
      </section>
    );
  }

  if (!result) return null;

  return (
    <section className="details-container">
      <div className="details-header">
        <div>
          <button className="back-button" onClick={onBack}>
            <ArrowLeft size={17} /> Back to documents
          </button>

          <h2>Invoice review</h2>
          <p>
            <FileText size={15} />
            {result.filename}
          </p>
        </div>

        <button className="save-button" onClick={handleSave} disabled={saving}>
          {saving ? (
            <LoaderCircle size={17} className="spin" />
          ) : (
            <Save size={17} />
          )}
          {saving ? "Saving..." : "Save corrections"}
        </button>
      </div>

      {error && (
        <div className="error-banner">
          <AlertCircle size={19} />
          <p>{error}</p>
        </div>
      )}

      {success && (
        <div className="success-banner">
          <CheckCircle2 size={19} />
          <p>{success}</p>
        </div>
      )}

      <div className="details-status">
        <span className={`status-badge ${result.status}`}>
          <span className="status-dot" />
          {result.status.replaceAll("_", " ")}
        </span>

        <span>
          Extraction method: {invoice?.extraction_method || "Unknown"}
        </span>

        {correctedFields.length > 0 && (
          <span>
            Manually corrected:{" "}
            {correctedFields.map((field) => field.replaceAll("_", " ")).join(", ")}
          </span>
        )}
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>Invoice information</h3>
          <span>Edit extracted values below</span>
        </div>

        <div className="invoice-fields-grid">
          {editableFields.map((field) => {
            const evidence = invoice?.field_evidence?.[field.key];

            return (
              <div className="invoice-field" key={field.key}>
                <label htmlFor={`invoice-${field.key}`}>{field.label}</label>

                <input
                  id={`invoice-${field.key}`}
                  type={field.type}
                  step={field.type === "number" ? "any" : undefined}
                  value={formData[field.key] ?? ""}
                  onChange={(event) =>
                    handleFieldChange(field.key, event.target.value)
                  }
                />

                {evidence && (
                  <span className="field-evidence">
                    Confidence: {Math.round(evidence.confidence * 100)}%
                    {evidence.page_number
                      ? ` · Page ${evidence.page_number}`
                      : ""}
                  </span>
                )}

                {evidence?.source_text && (
                  <span className="field-source">
                    Source: {evidence.source_text}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>Line items</h3>
          <span>{lineItems.length} items extracted</span>
        </div>

        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>DESCRIPTION</th>
                <th>QUANTITY</th>
                <th>UNIT PRICE</th>
                <th>AMOUNT</th>
                <th aria-label="Actions" />
              </tr>
            </thead>

            <tbody>
              {lineItems.length === 0 ? (
                <tr>
                  <td colSpan="5" className="empty-state">
                    No line items found.
                  </td>
                </tr>
              ) : (
                lineItems.map((item, index) => (
                  <tr key={index}>
                    {["description", "quantity", "unit_price", "amount"].map(
                      (key) => (
                        <td key={key}>
                          <input
                            className="line-item-input"
                            aria-label={`${key.replaceAll("_", " ")}, line ${index + 1}`}
                            type={key === "description" ? "text" : "number"}
                            step={key === "description" ? undefined : "any"}
                            value={item[key] ?? ""}
                            onChange={(event) =>
                              handleLineItemChange(
                                index,
                                key,
                                event.target.value,
                              )
                            }
                          />
                        </td>
                      ),
                    )}

                    <td>
                      <button
                        type="button"
                        className="icon-button"
                        onClick={() => handleRemoveLineItem(index)}
                        aria-label={`Remove line ${index + 1}`}
                      >
                        <Trash2 size={15} />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <button
          type="button"
          className="add-line-button"
          onClick={handleAddLineItem}
        >
          <Plus size={15} /> Add line item
        </button>
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>
            <ShieldCheck size={19} /> Validation results
          </h3>

          <span>
            {validation?.summary?.passed || 0} passed ·{" "}
            {validation?.summary?.warnings || 0} warnings ·{" "}
            {validation?.summary?.errors || 0} errors
          </span>
        </div>

        <div className="validation-list">
          {validation?.checks?.length ? (
            validation.checks.map((check, index) => (
              <div className="validation-item" key={`${check.rule}-${check.line_number ?? "all"}-${index}`}>
                {check.passed ? (
                  <CheckCircle2 size={18} className="validation-passed" />
                ) : check.severity === "warning" ? (
                  <TriangleAlert size={18} className="validation-warning" />
                ) : (
                  <AlertCircle size={18} className="validation-failed" />
                )}

                <div>
                  <strong>
                    {check.rule.replaceAll("_", " ")}
                    {check.line_number ? ` · line ${check.line_number}` : ""}
                  </strong>
                  <p>{check.message}</p>
                </div>

                <span className={`severity ${check.severity}`}>
                  {check.severity}
                </span>
              </div>
            ))
          ) : (
            <p>No validation checks available.</p>
          )}
        </div>
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>
            <Copy size={18} /> Duplicate detection
          </h3>
        </div>

        <p>{duplicate?.message || "No duplicate information available."}</p>

        <span
          className={`status-badge ${
            duplicate?.duplicate_found ? "review_required" : "invoice_extracted"
          }`}
        >
          {duplicate?.classification?.replaceAll("_", " ") || "Unknown"}
        </span>

        {duplicate?.matches?.length > 0 && (
          <ul className="duplicate-list">
            {duplicate.matches.map((match, index) => (
              <li key={match.document_id || index}>
                <strong>{match.filename || match.document_id}</strong>
                {" · "}
                {match.classification?.replaceAll("_", " ")}
                {match.existing_invoice_date
                  ? ` · dated ${match.existing_invoice_date}`
                  : ""}
                {match.existing_total ? ` · total ${match.existing_total}` : ""}
              </li>
            ))}
          </ul>
        )}
      </div>

      {invoice?.review_reasons?.length > 0 && (
        <div className="details-card">
          <h3>Review reasons</h3>
          <ul className="review-reasons">
            {invoice.review_reasons.map((reason, index) => (
              <li key={index}>{reason}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

export default DocumentDetails;
