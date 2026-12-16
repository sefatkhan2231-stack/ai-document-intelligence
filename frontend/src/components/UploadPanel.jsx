import {
  AlertCircle,
  CheckCircle2,
  FileText,
  LoaderCircle,
  UploadCloud,
  X,
} from "lucide-react";
import { useRef, useState } from "react";

import { uploadDocuments } from "../services/api";
import { getErrorMessage } from "../utils/errors";

const ALLOWED_EXTENSIONS = [
  ".pdf",
  ".jpg",
  ".jpeg",
  ".png",
  ".tif",
  ".tiff",
  ".xlsx",
  ".xls",
  ".csv",
];

const MAX_FILE_SIZE = 500 * 1024 * 1024;

function validateFile(file) {
  const extension = "." + file.name.split(".").pop().toLowerCase();

  if (!ALLOWED_EXTENSIONS.includes(extension)) {
    return "Unsupported file type.";
  }

  if (file.size === 0) {
    return "File is empty.";
  }

  if (file.size > MAX_FILE_SIZE) {
    return "File exceeds the 500 MB limit.";
  }

  return null;
}

function UploadPanel({ onUploaded }) {
  const inputRef = useRef(null);

  const [files, setFiles] = useState([]);
  const [results, setResults] = useState([]);
  const [progress, setProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");

  const addFiles = (selectedFiles) => {
    const incoming = Array.from(selectedFiles);

    setFiles((previous) => {
      const combined = [...previous];

      incoming.forEach((file) => {
        const exists = combined.some(
          (item) =>
            item.name === file.name &&
            item.size === file.size &&
            item.lastModified === file.lastModified,
        );

        if (!exists) combined.push(file);
      });

      return combined;
    });

    setResults([]);
    setError("");
  };

  const removeFile = (index) => {
    setFiles((previous) => previous.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (!files.length || uploading) return;

    const invalidFiles = files
      .map((file) => ({
        filename: file.name,
        error: validateFile(file),
      }))
      .filter((item) => item.error);

    if (invalidFiles.length) {
      setError(
        invalidFiles
          .map((item) => `${item.filename}: ${item.error}`)
          .join("\n"),
      );
      return;
    }

    try {
      setUploading(true);
      setProgress(0);
      setError("");
      setResults([]);

      const response = await uploadDocuments(files, setProgress);

      setResults(response.results || []);
      setFiles([]);

      // Refresh the dashboard, including any persisted failed records.
      await onUploaded?.();
    } catch (err) {
      setError(getErrorMessage(err, "Upload failed."));
    } finally {
      setUploading(false);
    }
  };

  return (
    <section className="upload-card">
      <div className="upload-heading">
        <div>
          <h2>Upload documents</h2>
          <p>Upload invoices and other documents for AI processing.</p>
        </div>

        <div className="upload-heading-icon">
          <UploadCloud size={21} />
        </div>
      </div>

      <div
        className={`drop-zone ${dragging ? "dragging" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(event) => {
          event.preventDefault();
          setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          if (!uploading) addFiles(event.dataTransfer.files);
        }}
      >
        <div className="drop-icon">
          <UploadCloud size={30} />
        </div>

        <h3>Drag and drop your files here</h3>

        <p>or choose files from your computer</p>

        <button
          type="button"
          className="browse-button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
        >
          Browse files
        </button>

        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          accept={ALLOWED_EXTENSIONS.join(",")}
          onChange={(event) => {
            addFiles(event.target.files);
            event.target.value = "";
          }}
        />

        <span className="supported-formats">
          PDF, JPG, PNG, TIFF, XLSX, XLS and CSV
        </span>
      </div>

      {files.length > 0 && (
        <div className="selected-files">
          <div className="selected-heading">
            <strong>Selected files ({files.length})</strong>
            <button
              type="button"
              onClick={() => setFiles([])}
              disabled={uploading}
            >
              Clear all
            </button>
          </div>

          {files.map((file, index) => (
            <div className="selected-file" key={`${file.name}-${index}`}>
              <FileText size={19} />

              <div className="selected-file-info">
                <strong>{file.name}</strong>
                <span>{(file.size / 1024).toFixed(1)} KB</span>
              </div>

              <button
                type="button"
                onClick={() => removeFile(index)}
                disabled={uploading}
                aria-label={`Remove ${file.name}`}
              >
                <X size={17} />
              </button>
            </div>
          ))}
        </div>
      )}

      {uploading && (
        <div className="upload-progress">
          <div className="progress-label">
            <span>
              <LoaderCircle size={15} className="spin" />
              {progress >= 100
                ? "Upload complete. Waiting for the server..."
                : "Uploading files..."}
            </span>
            <strong>{progress}%</strong>
          </div>

          <div
            className="progress-track"
            role="progressbar"
            aria-label="Upload progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progress}
          >
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {error && (
        <div className="upload-error">
          <AlertCircle size={18} />
          <pre>{error}</pre>
        </div>
      )}

      {files.length > 0 && (
        <button
          type="button"
          className="upload-submit"
          onClick={handleUpload}
          disabled={uploading}
        >
          {uploading ? "Uploading..." : `Upload ${files.length} file(s)`}
        </button>
      )}

      {results.length > 0 && (
        <div className="upload-results">
          <h3>Upload results</h3>

          {results.map((item, index) => (
            <div className="upload-result" key={`${item.filename}-${index}`}>
              {item.success ? (
                <CheckCircle2 color="#16a36a" size={19} />
              ) : (
                <AlertCircle color="#dc5555" size={19} />
              )}

              <div>
                <strong>{item.filename}</strong>
                <span>
                  {item.success
                    ? `Successfully queued (${item.document?.status})`
                    : item.error || "Upload failed"}
                </span>
              </div>
            </div>
          ))}

          <p className="result-summary">
            {results.filter((item) => item.success).length} successful,{" "}
            {results.filter((item) => !item.success).length} failed.
          </p>
        </div>
      )}
    </section>
  );
}

export default UploadPanel;
