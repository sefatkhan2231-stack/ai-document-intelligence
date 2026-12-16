import { CheckCircle2, FileText, Server, ShieldCheck } from "lucide-react";

function InfoItem({ icon: Icon, title, value, description }) {
  return (
    <div className="stat-card">
      <div className="stat-icon blue">
        <Icon size={21} />
      </div>
      <div className="stat-content">
        <p>{title}</p>
        <h2>{value}</h2>
        <span>{description}</span>
      </div>
    </div>
  );
}

function SettingsPanel() {
  const apiUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

  return (
    <section className="activity-card">
      <div className="section-heading">
        <div>
          <h2>System information</h2>
          <p>Application configuration and supported capabilities.</p>
        </div>
      </div>

      <div className="stats-grid">
        <InfoItem
          icon={Server}
          title="Backend API"
          value="Configured"
          description={apiUrl}
        />
        <InfoItem
          icon={FileText}
          title="Document processing"
          value="Enabled"
          description="Extraction, OCR and invoice processing"
        />
        <InfoItem
          icon={ShieldCheck}
          title="Validation"
          value="Enabled"
          description="Financial checks and duplicate detection"
        />
        <InfoItem
          icon={CheckCircle2}
          title="Search"
          value="Enabled"
          description="Keyword and semantic document search"
        />
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>Supported file formats</h3>
        </div>
        <p>PDF, JPG, JPEG, PNG, TIFF, XLSX, XLS and CSV.</p>
      </div>

      <div className="details-card">
        <div className="details-section-heading">
          <h3>Available capabilities</h3>
        </div>
        <ul>
          <li>Multi-document upload and background processing</li>
          <li>Text extraction and OCR for scanned documents</li>
          <li>Structured invoice data extraction</li>
          <li>Financial validation and duplicate detection</li>
          <li>Manual invoice correction and reprocessing</li>
          <li>PDF–PDF and PDF–Excel cross-document verification</li>
          <li>Keyword and semantic search</li>
          <li>Processing history and error tracking</li>
        </ul>
      </div>
    </section>
  );
}

export default SettingsPanel;
