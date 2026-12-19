import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText,
  BookOpen,
  Image as ImageIcon,
  Upload,
  Sparkles,
  Loader2,
  AlertCircle,
  RefreshCw,
  ArrowRight
} from "lucide-react";
import { documentService } from "../services/documentService";
import { useAuth } from "../context/AuthContext";

function formatDate(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric"
  });
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [documents, setDocuments] = useState([]);
  const [totalDocuments, setTotalDocuments] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDocuments = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await documentService.getDocuments();
      const list = Array.isArray(data?.documents) ? data.documents : [];
      setDocuments(list);
      setTotalDocuments(
        typeof data?.total_documents === "number" ? data.total_documents : list.length
      );
    } catch (err) {
      setError(err.friendlyMessage || "Failed to load workspace statistics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const stats = useMemo(() => {
    const totalPages = documents.reduce((sum, doc) => sum + (doc.total_pages || 0), 0);
    const totalImages = documents.reduce((sum, doc) => sum + (doc.total_images || 0), 0);
    return { totalPages, totalImages };
  }, [documents]);

  const recentDocuments = useMemo(() => documents.slice(0, 5), [documents]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-heading">Welcome to ContextIQ</h2>
          <p className="page-description">
            Your intelligent workspace for multimodal document understanding, contextual
            retrieval, and grounded AI responses.
          </p>
        </div>

        <div className="quick-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => navigate("/documents")}
          >
            <Upload size={16} />
            <span>Upload Document</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => navigate("/chat")}
          >
            <Sparkles size={16} />
            <span>Ask ContextIQ</span>
          </button>
        </div>
      </div>

      <div className="stats-grid">
        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Documents</div>
            <div className="stat-value">{loading ? "—" : totalDocuments}</div>
          </div>
          <span className="stat-icon">
            <FileText size={19} />
          </span>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Pages Processed</div>
            <div className="stat-value">{loading ? "—" : stats.totalPages}</div>
          </div>
          <span className="stat-icon is-blue">
            <BookOpen size={19} />
          </span>
        </div>

        <div className="card stat-card">
          <div>
            <div className="stat-label">Total Images Extracted</div>
            <div className="stat-value">{loading ? "—" : stats.totalImages}</div>
          </div>
          <span className="stat-icon">
            <ImageIcon size={19} />
          </span>
        </div>
      </div>

      <div className="card section-card">
        <div className="section-header">
          <h3 className="section-title">Recent Documents</h3>
          {documents.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ height: 32, padding: "0 12px", fontSize: 13 }}
              onClick={() => navigate("/documents")}
            >
              <span>View all</span>
              <ArrowRight size={14} />
            </button>
          )}
        </div>

        {loading ? (
          <div className="loading-state">
            <Loader2 size={22} className="spinner" />
            <span>Loading your documents...</span>
          </div>
        ) : error ? (
          <div className="error-state">
            <AlertCircle size={22} />
            <span>{error}</span>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={fetchDocuments}
            >
              <RefreshCw size={15} />
              <span>Retry</span>
            </button>
          </div>
        ) : recentDocuments.length === 0 ? (
          <div className="empty-state">
            <FileText size={26} />
            <div>
              <strong>No documents indexed yet</strong>
              <p style={{ margin: "4px 0 0 0", fontSize: 13 }}>
                Your workspace is empty. Upload a PDF in the next stage to begin
                multimodal indexing.
              </p>
            </div>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => navigate("/documents")}
            >
              <Upload size={16} />
              <span>Go to My Documents</span>
            </button>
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
                  <th>Indexed</th>
                </tr>
              </thead>
              <tbody>
                {recentDocuments.map((doc) => (
                  <tr key={doc.document_id}>
                    <td>
                      <div className="doc-name-cell">
                        <FileText size={16} color="var(--color-primary)" />
                        <span>{doc.filename}</span>
                      </div>
                    </td>
                    <td>{doc.total_pages ?? 0}</td>
                    <td>{doc.total_chunks ?? 0}</td>
                    <td>{doc.total_images ?? 0}</td>
                    <td>{formatDate(doc.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
