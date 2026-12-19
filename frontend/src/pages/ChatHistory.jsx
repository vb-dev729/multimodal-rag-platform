import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  History,
  MessageSquare,
  Trash2,
  Sparkles,
  Loader2,
  AlertCircle,
  RefreshCw,
  X
} from "lucide-react";
import toast from "react-hot-toast";
import { chatService } from "../services/chatService";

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

function getConversationLabel(conv) {
  if (conv?.first_message && conv.first_message.trim()) {
    return conv.first_message.trim();
  }
  return conv?.title || "Untitled Conversation";
}

export default function ChatHistory() {
  const navigate = useNavigate();

  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadConversations = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await chatService.listConversations();
      setConversations(Array.isArray(data?.conversations) ? data.conversations : []);
    } catch (err) {
      setError(err.friendlyMessage || "Failed to load conversation history.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await chatService.deleteConversation(deleteTarget.conversation_id);
      toast.success("Conversation deleted.");
      setDeleteTarget(null);
      await loadConversations();
    } catch (err) {
      toast.error(err.friendlyMessage || "Failed to delete conversation.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-heading">Chat History</h2>
          <p className="page-description">
            Resume any saved multimodal RAG conversation or remove old threads.
          </p>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          onClick={() => navigate("/chat")}
        >
          <Sparkles size={16} />
          <span>New Conversation</span>
        </button>
      </div>

      <div className="card section-card">
        {loading ? (
          <div className="loading-state">
            <Loader2 size={22} className="spinner" />
            <span>Loading conversations...</span>
          </div>
        ) : error ? (
          <div className="error-state">
            <AlertCircle size={22} />
            <span>{error}</span>
            <button type="button" className="btn btn-secondary" onClick={loadConversations}>
              <RefreshCw size={15} />
              <span>Retry</span>
            </button>
          </div>
        ) : conversations.length === 0 ? (
          <div className="empty-state">
            <span className="stat-icon is-blue">
              <History size={20} />
            </span>
            <strong>No saved conversations yet</strong>
            <span style={{ fontSize: 13 }}>
              Start a conversation in ContextIQ Assistant to save your chat history here.
            </span>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => navigate("/chat")}
            >
              <Sparkles size={15} />
              <span>Ask ContextIQ</span>
            </button>
          </div>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="doc-table">
              <thead>
                <tr>
                  <th>Conversation</th>
                  <th>Messages</th>
                  <th>Last Activity</th>
                  <th style={{ textAlign: "right" }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {conversations.map((conv) => (
                  <tr
                    key={conv.conversation_id}
                    style={{ cursor: "pointer" }}
                    onClick={() =>
                      navigate(`/chat?conversationId=${conv.conversation_id}`)
                    }
                  >
                    <td>
                      <div className="doc-name-cell">
                        <MessageSquare
                          size={16}
                          color="var(--color-primary)"
                          style={{ flexShrink: 0 }}
                        />
                        <div style={{ minWidth: 0 }}>
                          <div
                            style={{
                              maxWidth: 460,
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis"
                            }}
                          >
                            {getConversationLabel(conv)}
                          </div>
                          <div style={{ fontSize: 11, color: "var(--color-text-muted)" }}>
                            {conv.conversation_id}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td>{conv.message_count ?? 0}</td>
                    <td>{formatDate(conv.updated_at || conv.created_at)}</td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div className="row-actions">
                        <button
                          type="button"
                          className="btn btn-secondary"
                          style={{ height: 30, padding: "0 10px", fontSize: 12 }}
                          onClick={() =>
                            navigate(`/chat?conversationId=${conv.conversation_id}`)
                          }
                        >
                          Open
                        </button>
                        <button
                          type="button"
                          className="icon-btn is-danger"
                          title="Delete conversation"
                          aria-label="Delete conversation"
                          onClick={() => setDeleteTarget(conv)}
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

      {deleteTarget && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-conv-title"
          onClick={() => !deleting && setDeleteTarget(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 id="delete-conv-title" className="modal-title">
                Delete Conversation
              </h3>
              <button
                type="button"
                className="icon-btn"
                onClick={() => !deleting && setDeleteTarget(null)}
                disabled={deleting}
                aria-label="Close delete confirmation"
              >
                <X size={15} />
              </button>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: "var(--color-text-secondary)" }}>
              Are you sure you want to delete this conversation and all of its messages?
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
                    <span>Delete</span>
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
