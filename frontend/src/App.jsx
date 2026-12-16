import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock3,
  FileText,
  Files,
  GitCompareArrows,
  LayoutDashboard,
  Menu,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  UploadCloud,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import "./App.css";
import { getDocuments } from "./services/api";

import ActivityPanel from "./components/ActivityPanel";
import ComparePanel from "./components/ComparePanel";
import DocumentDetails from "./components/DocumentDetails";
import DocumentsPanel from "./components/DocumentsPanel";
import SearchPanel from "./components/SearchPanel";
import SettingsPanel from "./components/SettingsPanel";
import UploadPanel from "./components/UploadPanel";
import { getErrorMessage } from "./utils/errors";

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

  if (Number.isNaN(date.getTime())) return "—";

  return date.toLocaleString();
}

function formatFileSize(bytes) {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function StatCard({ title, value, description, icon: Icon, color }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${color}`}>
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

function App() {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeView, setActiveView] = useState("overview");
  const [selectedDocument, setSelectedDocument] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const fetchDocuments = useCallback(
    async ({ silent = false, initial = false } = {}) => {
      try {
        // The first load already starts with loading=true.
        if (!silent && !initial) {
          setLoading(true);
        }

        const data = await getDocuments();

        if (!Array.isArray(data)) {
          throw new Error("Unexpected document-list response.");
        }

        setDocuments(data);
        setError("");
      } catch (err) {
        setError(getErrorMessage(err, "Unable to load documents."));
      } finally {
        if (!silent) {
          setLoading(false);
        }
      }
    },
    [],
  );

  useEffect(() => {
    // Fetch-on-mount: state is only set after the request resolves.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchDocuments({ initial: true });
  }, [fetchDocuments]);

  const total = documents.length;

  const completed = documents.filter(
    (doc) => doc.status === "invoice_extracted",
  ).length;

  const reviewing = documents.filter(
    (doc) => doc.status === "review_required",
  ).length;

  const failed = documents.filter((doc) => doc.status === "failed").length;

  const active = documents.filter((doc) =>
    ["queued", "processing"].includes(doc.status),
  ).length;

  useEffect(() => {
    if (active === 0) return;

    const interval = setInterval(() => {
      fetchDocuments({ silent: true });
    }, 2000);

    return () => clearInterval(interval);
  }, [active, fetchDocuments]);

  const handleOpenDocument = (doc) => {
    if (!["invoice_extracted", "review_required"].includes(doc.status)) {
      return;
    }

    setSelectedDocument(doc);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleNavigation = (view) => {
    setSidebarOpen(false);

    if (selectedDocument) {
      setSelectedDocument(null);
      fetchDocuments({ silent: true });
    }

    setActiveView(view);

    requestAnimationFrame(() => {
      if (view === "overview") {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }

      if (view === "documents") {
        document
          .getElementById("documents-section")
          ?.scrollIntoView({ behavior: "smooth" });
      }
    });
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <button
          type="button"
          className="sidebar-close"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation menu"
        >
          <X size={21} />
        </button>
        <div className="brand">
          <div className="brand-icon">
            <Files size={23} />
          </div>

          <div>
            <h2>DocuMind</h2>
            <span>Intelligence Platform</span>
          </div>
        </div>

        <div className="sidebar-section">
          <p className="sidebar-label">WORKSPACE</p>

          <button
            type="button"
            className={`nav-item ${activeView === "overview" ? "active" : ""}`}
            onClick={() => handleNavigation("overview")}
          >
            <LayoutDashboard size={18} />
            <span>Overview</span>
          </button>

          <button
            type="button"
            className={`nav-item ${activeView === "documents" ? "active" : ""}`}
            onClick={() => handleNavigation("documents")}
          >
            <FileText size={18} />
            <span>Documents</span>
          </button>

          <button
            type="button"
            className={`nav-item ${activeView === "compare" ? "active" : ""}`}
            onClick={() => handleNavigation("compare")}
          >
            <GitCompareArrows size={18} />
            <span>Invoice Comparison</span>
          </button>

          <button
            type="button"
            className={`nav-item ${activeView === "search" ? "active" : ""}`}
            onClick={() => handleNavigation("search")}
          >
            <Search size={18} />
            <span>Search</span>
          </button>

          <p className="sidebar-label settings-label">SYSTEM</p>

          <button
            type="button"
            className={`nav-item ${activeView === "activity" ? "active" : ""}`}
            onClick={() => handleNavigation("activity")}
          >
            <Activity size={18} />
            <span>Processing activity</span>
          </button>

          <button
            type="button"
            className={`nav-item ${activeView === "settings" ? "active" : ""}`}
            onClick={() => handleNavigation("settings")}
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>
        </div>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="online-dot" />
            <div>
              <strong>Workspace</strong>
              <p>Document system</p>
            </div>
          </div>
        </div>
      </aside>
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation menu"
        />
      )}

      <main className="main-content">
        {selectedDocument ? (
          <>
            <header className="topbar">
              <button
                type="button"
                className="menu-toggle"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={sidebarOpen}
              >
                <Menu size={22} />
              </button>

              <div>
                <p className="breadcrumb">Workspace / Documents / Review</p>
                <h1>Document details</h1>
              </div>
              <div className="topbar-actions">
                <div className="user-avatar">AI</div>
              </div>
            </header>

            <DocumentDetails
              documentId={selectedDocument.id}
              onBack={() => {
                setSelectedDocument(null);
                fetchDocuments();
              }}
            />
          </>
        ) : (
          <>
            <header className="topbar">
              <button
                type="button"
                className="menu-toggle"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={sidebarOpen}
              >
                <Menu size={22} />
              </button>
              <div>
                <p className="breadcrumb">
                  Workspace /{" "}
                  {activeView === "search"
                    ? "Search"
                    : activeView === "activity"
                      ? "Processing activity"
                      : activeView === "documents"
                        ? "Documents"
                        : activeView === "compare"
                          ? "Invoice Comparison"
                          : activeView === "settings"
                            ? "Settings"
                            : "Overview"}
                </p>

                <h1>
                  {activeView === "search"
                    ? "Document Search"
                    : activeView === "activity"
                      ? "Processing Activity"
                      : activeView === "documents"
                        ? "Documents"
                        : activeView === "compare"
                          ? "Invoice Comparison"
                          : activeView === "settings"
                            ? "Settings"
                            : "Dashboard"}
                </h1>
              </div>

              <div className="topbar-actions">
                <div className="user-avatar">AI</div>
              </div>
            </header>

            {activeView === "compare" ? (
              <ComparePanel documents={documents} loading={loading} />
            ) : activeView === "search" ? (
              <SearchPanel />
            ) : activeView === "activity" ? (
              <ActivityPanel
                documents={documents}
                loading={loading}
                onRefresh={fetchDocuments}
              />
            ) : activeView === "documents" ? (
              <DocumentsPanel
                documents={documents}
                loading={loading}
                error={error}
                onRefresh={fetchDocuments}
                onOpenDocument={handleOpenDocument}
              />
            ) : activeView === "settings" ? (
              <SettingsPanel />
            ) : (
              <>
                <section className="welcome-section">
                  <div>
                    <h2>Document overview</h2>
                    <p>
                      Monitor document processing, extraction, and validation
                      from one place.
                    </p>
                  </div>

                  <button
                    className="refresh-button"
                    onClick={fetchDocuments}
                    disabled={loading}
                  >
                    <RefreshCw size={16} className={loading ? "spin" : ""} />
                    Refresh
                  </button>
                </section>

                {error && (
                  <div className="error-banner">
                    <AlertCircle size={19} />
                    <div>
                      <strong>Could not load documents</strong>
                      <p>{error}</p>
                    </div>
                  </div>
                )}

                <UploadPanel onUploaded={fetchDocuments} />

                <section className="stats-grid">
                  <StatCard
                    title="Total documents"
                    value={loading ? "—" : total}
                    description="Documents in the database"
                    icon={Files}
                    color="blue"
                  />

                  <StatCard
                    title="Invoices extracted"
                    value={loading ? "—" : completed}
                    description="Successfully extracted"
                    icon={CheckCircle2}
                    color="green"
                  />

                  <StatCard
                    title="Needs review"
                    value={loading ? "—" : reviewing}
                    description="Require manual verification"
                    icon={ShieldCheck}
                    color="orange"
                  />

                  <StatCard
                    title="Failed"
                    value={loading ? "—" : failed}
                    description="Processing failures"
                    icon={AlertCircle}
                    color="red"
                  />
                </section>

                <section className="activity-card" id="documents-section">
                  <div className="section-heading">
                    <div>
                      <h2>Recent documents</h2>
                      <p>Your latest uploaded and processed documents</p>
                    </div>

                    <span className="document-count">
                      {loading ? "Loading..." : `${total} documents`}
                    </span>
                  </div>

                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>DOCUMENT</th>
                          <th>FILE SIZE</th>
                          <th>STATUS</th>
                          <th>PROCESSING PROGRESS</th>
                          <th>UPLOADED</th>
                        </tr>
                      </thead>

                      <tbody>
                        {loading ? (
                          <tr>
                            <td colSpan="5" className="empty-state">
                              Loading documents...
                            </td>
                          </tr>
                        ) : documents.length === 0 ? (
                          <tr>
                            <td colSpan="5" className="empty-state">
                              <UploadCloud size={28} />
                              <strong>No documents yet</strong>
                              <span>Uploaded documents will appear here.</span>
                            </td>
                          </tr>
                        ) : (
                          documents.map((doc) => (
                            <tr
                              key={doc.id}
                              className={
                                [
                                  "invoice_extracted",
                                  "review_required",
                                ].includes(doc.status)
                                  ? "clickable-row"
                                  : ""
                              }
                              onClick={() => handleOpenDocument(doc)}
                            >
                              <td>
                                <div className="document-cell">
                                  <div className="file-icon">
                                    <FileText size={19} />
                                  </div>

                                  <div className="document-name">
                                    <strong>{doc.original_filename}</strong>
                                    <span>
                                      {doc.file_extension?.toUpperCase() ||
                                        "FILE"}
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

                              <td>
                                {(() => {
                                  const isFailed =
                                    doc.status === "failed" ||
                                    Boolean(doc.error_message);

                                  const isCompleted = [
                                    "invoice_extracted",
                                    "review_required",
                                    "processed",
                                  ].includes(doc.status);

                                  const percentage = isFailed
                                    ? Math.min(doc.processing_progress || 0, 99)
                                    : isCompleted
                                      ? 100
                                      : Math.min(
                                          doc.processing_progress || 0,
                                          100,
                                        );

                                  const step = isFailed
                                    ? "Processing failed"
                                    : isCompleted
                                      ? "Completed"
                                      : doc.processing_step ||
                                        "Waiting for processing";

                                  return (
                                    <div
                                      className={`document-progress ${isFailed ? "failed" : ""}`}
                                    >
                                      <div className="document-progress-info">
                                        <span>{step}</span>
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
                                  );
                                })()}
                              </td>

                              <td>{formatDate(doc.created_at)}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  <div className="table-footer">
                    <span>
                      Showing {documents.length} of up to 100 documents
                    </span>
                    <span>
                      <Clock3 size={14} />
                      {active} currently active
                    </span>
                  </div>
                </section>

                <footer className="footer">
                  AI Document Intelligence System
                  <span>Backend-connected dashboard</span>
                </footer>
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}

export default App;
