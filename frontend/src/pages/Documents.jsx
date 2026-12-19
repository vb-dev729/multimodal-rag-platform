import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  FileText,
  Upload,
  Search,
  Trash2,
  Eye,
  X,
  Loader2,
  AlertCircle,
  RefreshCw,
  CheckCircle2,
  FileUp
} from "lucide-react";
import toast from "react-hot-toast";
import { documentService } from "../services/documentService";

const MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024;

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  });
}

function isPdfFile(file) {
  if (!file) return false;
  return (
    file.type === "application/pdf" ||
    file.name.toLowerCase().endsWith(".pdf")
  );
}

export default function Documents() {
  const fileInputRef = useRef(null);

  const [documents, setDocuments] = useState([]);
  const [totalDocuments, setTotalDocuments] = useState(0);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  // Upload state
  const [selectedFile, setSelectedFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState("");

  // Details modal state
  const [detailDoc, setDetailDoc] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setListError("");
    try {
      const data = await documentService.getDocuments();
      const list = Array.isArray(data?.documents) ? data.documents : [];
      setDocuments(list);
      setTotalDocuments(
        typeof data?.total_documents === "number" ? data.total_documents : list.length
      );
    } catch (err) {
      setListError(err.friendlyMessage || "Failed to load documents.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const filteredDocuments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return documents;
    return documents.filter(
      (doc) =>
        doc.filename?.toLowerCase().includes(q) ||
        doc.document_id?.toLowerCase().includes(q)
    );
  }, [documents, searchQuery]);

  const handleSelectFile = (file) => {
    if (!file || uploading) return;
    setUploadError("");
    setUploadResult(null);

    if (!isPdfFile(file)) {
      const msg = "Only PDF files (.pdf) are supported.";
      setUploadError(msg);
      toast.error(msg);
      return;
    }

    if (file.size > MAX_FILE_SIZE_BYTES) {
      const msg = "File size exceeds the 20 MB backend limit.";
      setUploadError(msg);
      toast.error(msg);
      return;
    }

    setSelectedFile(file);
    setUploadProgress(0);
  };

  const handleCancelSelection = () => {
    if (uploading) return;
    setSelectedFile(null);
    setUploadProgress(0);
    setUploadError("");
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleUpload = async () => {
    if (!selectedFile || uploading) return;

    setUploading(true);
    setUploadProgress(0);
    setUploadError("");
    setUploadResult(null);

    try {
      const result = await documentService.uploadDocument(
        selectedFile,
        (percent) => setUploadProgress(percent)
      );
      setUploadResult(result);
      setSelectedFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }

      if (result?.image_ingestion_error) {
        toast.success("Text indexed, but image ingestion reported an error.");
      } else {
        toast.success(`"${result?.filename || selectedFile.name}" indexed successfully.`);
      }

      await loadDocuments();
    } catch (err) {
      const msg = err.friendlyMessage || "Document upload failed.";
      setUploadError(msg);
      toast.error(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleOpenDetails = async (documentId) => {
    setDetailDoc({ document_id: documentId });
    setDetailLoading(true);
    setDetailError("");
    try {
      const data = await documentService.getDocument(documentId);
      setDetailDoc(data);
    } catch (err) {
      setDetailError(err.friendlyMessage || "Failed to load document details.");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await documentService.deleteDocument(deleteTarget.document_id);
      toast.success(`Deleted "${deleteTarget.filename}".`);
      setDeleteTarget(null);
      if (detailDoc?.document_id === deleteTarget.document_id) {
        setDetailDoc(null);
      }
      await loadDocuments();
    } catch (err) {
      toast.error(err.friendlyMessage || "Failed to delete document.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-heading">My Documents</h2>
          <p className="page-description">
            Upload PDF documents for text chunking, vector embedding, and visual diagram
            extraction, or inspect and manage your indexed files.
          </p>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
        >
          <Upload size={16} />
          <span>Upload Document</span>
        </button>
      </div>

      {/* Upload Section */}
      <div className="card upload-card">
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          style={{ display: "none" }}
          onChange={(e) => handleSelectFile(e.target.files?.[0])}
          disabled={uploading}
        />

        <div
          className={`dropzone ${isDragging ? "is-dragging" : ""}`}
          role="button"
          tabIndex={0}
          onClick={() => !uploading && fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !uploading) {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            if (!uploading) setIsDragging(true);
          }}
          onDragLeave={(e) => {
            e.preventDefault();
            setIsDragging(false);
          }}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            if (!uploading) {
              handleSelectFile(e.dataTransfer.files?.[0]);
            }
          }}
        >
          <div className="dropzone-icon">
            <FileUp size={20} />
          </div>
          <div className="dropzone-title">
            Drag and drop a PDF here, or click to browse
          </div>
          <div className="dropzone-hint">
            Supported format: PDF only (.pdf) &middot; Maximum file size: 20 MB
          </div>
        </div>

        {uploadError && (
          <div
            className="auth-alert auth-alert-error"
            style={{ marginTop: 14, marginBottom: 0 }}
            role="alert"
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{uploadError}</span>
          </div>
        )}

        {selectedFile && (
          <div className="selected-file-bar">
            <div className="selected-file-meta">
              <FileText size={18} color="var(--color-primary)" />
              <div>
                <div className="selected-file-name">{selectedFile.name}</div>
                <div className="selected-file-size">
                  {formatBytes(selectedFile.size)}
                </div>
              </div>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ height: 34, padding: "0 12px", fontSize: 13 }}
                onClick={handleCancelSelection}
                disabled={uploading}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-primary"
                style={{ height: 34, padding: "0 14px", fontSize: 13 }}
                onClick={handleUpload}
                disabled={uploading}
              >
                {uploading ? (
                  <>
                    <Loader2 size={14} className="spinner" />
                    <span>
                      {uploadProgress < 100
                        ? `Uploading ${uploadProgress}%`
                        : "Indexing..."}
                    </span>
                  </>
                ) : (
                  <>
                    <Upload size={14} />
                    <span>Start Upload</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {uploading && (
          <div className="progress-track" aria-label="Upload progress">
            <div
              className="progress-fill"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        )}

        {uploadResult && (
          <div className="upload-result-banner" role="status">
            <div className="upload-result-header">
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <CheckCircle2 size={16} />
                <span>Document Processed</span>
              </span>
              <button
                type="button"
                className="input-icon-right-btn"
                style={{ position: "static" }}
                onClick={() => setUploadResult(null)}
                aria-label="Dismiss upload summary"
              >
                <X size={15} />
              </button>
            </div>

            <div className="upload-result-grid">
              <div>
                <div className="upload-result-item-label">Filename</div>
                <div className="upload-result-item-value">
                  {uploadResult.filename ?? "—"}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Document ID</div>
                <div className="upload-result-item-value">
                  {uploadResult.document_id ?? "—"}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Total Pages</div>
                <div className="upload-result-item-value">
                  {uploadResult.total_pages ?? "—"}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Total Chunks</div>
                <div className="upload-result-item-value">
                  {uploadResult.total_chunks ?? "—"}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Embedding Dim</div>
                <div className="upload-result-item-value">
                  {uploadResult.embedding_dimension ?? "—"}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Images Extracted</div>
                <div className="upload-result-item-value">
                  {uploadResult.total_images_extracted ?? 0}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Images Stored</div>
                <div className="upload-result-item-value">
                  {uploadResult.total_images_stored ?? 0}
                </div>
              </div>
              <div>
                <div className="upload-result-item-label">Status</div>
                <div className="upload-result-item-value">
                  {uploadResult.status ?? "—"}
                </div>
              </div>
            </div>

            {uploadResult.image_ingestion_error && (
              <div
                style={{
                  marginTop: 10,
                  fontSize: 12,
                  color: "var(--color-warning)"
                }}
              >
                Image ingestion notice: {uploadResult.image_ingestion_error}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Document List */}
      <div className="card section-card">
        <div className="toolbar-row">
          <div className="search-box">
            <Search size={15} className="input-icon-left" />
            <input
              type="search"
              placeholder="Filter by filename or document ID..."
              className="form-input has-icon-left"
              style={{ height: 36 }}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <span className="badge">
            {filteredDocuments.length} of {totalDocuments} documents
          </span>
        </div>

        {loading ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 12, padding: "8px 0" }}>
            {[1, 2, 3].map((row) => (
              <div
                key={row}
                style={{ display: "grid", gridTemplateColumns: "2fr 1fr 1fr 1fr", gap: 12 }}
              >
                <div className="skeleton-line" />
                <div className="skeleton-line" />
                <div className="skeleton-line" />
                <div className="skeleton-line" />
              </div>
            ))}
          </div>
        ) : listError ? (
          <div className="error-state">
            <AlertCircle size={22} />
            <span>{listError}</span>
            <button type="button" className="btn btn-secondary" onClick={loadDocuments}>
              <RefreshCw size={15} />
              <span>Retry</span>
            </button>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="empty-state">
            <FileText size={26} />
            <strong>
              {documents.length === 0
                ? "No documents uploaded yet"
                : "No matching documents"}
            </strong>
            <span style={{ fontSize: 13 }}>
              {documents.length === 0
                ? "Select or drop a PDF above to index your first document."
                : "Try clearing or changing your search filter."}
            </span>
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Pages</th>
                  <th>Chunks</th>
                  <th>Images</th>
                  <th>Uploaded</th>
                  <th style={{ textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredDocuments.map((doc) => (
                  <tr key={doc.document_id}>
                    <td>
                      <div className="doc-name-cell">
                        <FileText size={16} color="var(--color-primary)" style={{ flexShrink: 0 }} />
                        <div>
                          <div>{doc.filename}</div>
                          <div style={{ fontSize: 11, color: "var(--color-text-muted)" }}>
                            {doc.document_id}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td>{doc.total_pages ?? 0}</td>
                    <td>{doc.total_chunks ?? 0}</td>
                    <td>{doc.total_images ?? 0}</td>
                    <td>{formatDate(doc.created_at)}</td>
                    <td>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="icon-btn"
                          title="View details"
                          aria-label={`View details for ${doc.filename}`}
                          onClick={() => handleOpenDetails(doc.document_id)}
                        >
                          <Eye size={15} />
                        </button>
                        <button
                          type="button"
                          className="icon-btn is-danger"
                          title="Delete document"
                          aria-label={`Delete ${doc.filename}`}
                          onClick={() => setDeleteTarget(doc)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Document Details Modal */}
      {detailDoc && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="detail-modal-title"
          onClick={() => setDetailDoc(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 id="detail-modal-title" className="modal-title">
                Document Details
              </h3>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setDetailDoc(null)}
                aria-label="Close document details"
              >
                <X size={15} />
              </button>
            </div>

            {detailLoading ? (
              <div className="loading-state" style={{ padding: "24px 0" }}>
                <Loader2 size={20} className="spinner" />
                <span>Loading metadata...</span>
              </div>
            ) : detailError ? (
              <div className="auth-alert auth-alert-error" style={{ marginBottom: 0 }}>
                <AlertCircle size={16} />
                <span>{detailError}</span>
              </div>
            ) : (
              <div className="detail-list">
                <div className="detail-row">
                  <span className="detail-label">Filename</span>
                  <span className="detail-value">{detailDoc.filename ?? "—"}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Document ID</span>
                  <span className="detail-value">{detailDoc.document_id ?? "—"}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Total Pages</span>
                  <span className="detail-value">{detailDoc.total_pages ?? 0}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Total Chunks</span>
                  <span className="detail-value">{detailDoc.total_chunks ?? 0}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Total Images</span>
                  <span className="detail-value">{detailDoc.total_images ?? 0}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Created At</span>
                  <span className="detail-value">{formatDate(detailDoc.created_at)}</span>
                </div>
              </div>
            )}

            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setDetailDoc(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-modal-title"
          onClick={() => !deleting && setDeleteTarget(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 id="delete-modal-title" className="modal-title">
                Delete Document
              </h3>
              <button
                type="button"
                className="icon-btn"
                onClick={() => !deleting && setDeleteTarget(null)}
                aria-label="Close delete confirmation"
                disabled={deleting}
              >
                <X size={15} />
              </button>
            </div>

            <p style={{ margin: 0, color: "var(--color-text-secondary)", fontSize: 13 }}>
              Are you sure you want to permanently delete{" "}
              <strong style={{ color: "var(--color-text)" }}>
                {deleteTarget.filename}
              </strong>
              ? This removes the document, its text chunks, and extracted image records.
            </p>

            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger-outline"
                style={{
                  backgroundColor: "var(--color-error)",
                  color: "#FFFFFF",
                  borderColor: "var(--color-error)"
                }}
                onClick={handleConfirmDelete}
                disabled={deleting}
              >
                {deleting ? (
                  <>
                    <Loader2 size={15} className="spinner" />
                    <span>Deleting...</span>
                  </>
                ) : (
                  <>
                    <Trash2 size={15} />
                    <span>Delete Document</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
