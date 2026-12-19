import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Sparkles,
  Send,
  Plus,
  FileText,
  Image as ImageIcon,
  ChevronDown,
  ChevronUp,
  Loader2,
  X,
  AlertCircle,
  Trash2,
  MessageSquare,
  Maximize2
} from "lucide-react";
import toast from "react-hot-toast";
import { chatService } from "../services/chatService";
import { documentService } from "../services/documentService";
import { useAuth } from "../context/AuthContext";

function formatShortDate(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function getConversationLabel(conv) {
  if (conv?.first_message && conv.first_message.trim()) {
    return conv.first_message.trim();
  }
  return conv?.title || "Untitled Conversation";
}

function ImageSourceCard({ item, onExpand }) {
  const [objectUrl, setObjectUrl] = useState(null);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);

  const imagePath =
    item?.image_url || (item?.image_id ? `/images/${item.image_id}` : null);

  useEffect(() => {
    if (!imagePath) {
      setObjectUrl(null);
      setFailed(true);
      return;
    }

    let active = true;
    let createdUrl = null;
    setLoading(true);
    setFailed(false);

    chatService
      .fetchImageObjectUrl(imagePath)
      .then((url) => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setObjectUrl(url);
      })
      .catch(() => {
        if (active) {
          setObjectUrl(null);
          setFailed(true);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [imagePath]);

  return (
    <div className="source-card">
      <div
        className={`image-preview-box ${objectUrl ? "is-clickable" : ""}`}
        onClick={() => objectUrl && onExpand?.({ item, objectUrl })}
        title={objectUrl ? "Click to expand image" : undefined}
      >
        {loading ? (
          <>
            <Loader2 size={18} className="spinner" />
            <span>Loading preview...</span>
          </>
        ) : objectUrl && !failed ? (
          <>
            <img
              src={objectUrl}
              alt={item.image_filename || "Retrieved document image"}
            />
            <span
              style={{
                position: "absolute",
                right: 6,
                bottom: 6,
                backgroundColor: "rgba(15, 23, 42, 0.65)",
                color: "#FFFFFF",
                borderRadius: 6,
                padding: "3px 5px",
                display: "inline-flex"
              }}
            >
              <Maximize2 size={11} />
            </span>
          </>
        ) : (
          <>
            <ImageIcon size={20} />
            <span>Preview unavailable</span>
          </>
        )}
      </div>

      <div className="source-card-title">
        <span>{item.source || "Image Source"}</span>
        {item.page_number != null && (
          <span className="badge">p. {item.page_number}</span>
        )}
      </div>
      <div className="source-card-meta">{item.document_name || "—"}</div>
      {item.image_filename && (
        <div className="source-card-meta">File: {item.image_filename}</div>
      )}
    </div>
  );
}

function AssistantMessage({ message, onExpandImage }) {
  const [showTextSources, setShowTextSources] = useState(false);
  const [showImageSources, setShowImageSources] = useState(false);

  const textSources = Array.isArray(message.textSources) ? message.textSources : [];
  const imageSources = Array.isArray(message.imageSources) ? message.imageSources : [];

  return (
    <div className="chat-row">
      <span className="chat-avatar is-assistant" aria-hidden="true">
        <Sparkles size={15} />
      </span>

      <div className="chat-bubble is-assistant">
        {message.error ? (
          <div className="auth-alert auth-alert-error" style={{ marginBottom: 0 }}>
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{message.content}</span>
          </div>
        ) : (
          <div className="markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content || ""}
            </ReactMarkdown>
          </div>
        )}

        {(textSources.length > 0 || imageSources.length > 0) && (
          <div className="sources-section">
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
              {textSources.length > 0 && (
                <button
                  type="button"
                  className="sources-toggle"
                  onClick={() => setShowTextSources((prev) => !prev)}
                >
                  <FileText size={13} />
                  <span>Text Sources ({textSources.length})</span>
                  {showTextSources ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </button>
              )}

              {imageSources.length > 0 && (
                <button
                  type="button"
                  className="sources-toggle"
                  onClick={() => setShowImageSources((prev) => !prev)}
                >
                  <ImageIcon size={13} />
                  <span>Image Sources ({imageSources.length})</span>
                  {showImageSources ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </button>
              )}
            </div>

            {showTextSources && textSources.length > 0 && (
              <div className="sources-grid">
                {textSources.map((src, idx) => (
                  <div key={`${src.chunk_id || idx}`} className="source-card">
                    <div className="source-card-title">
                      <span>{src.source || `Source ${idx + 1}`}</span>
                      {src.page_number != null && (
                        <span className="badge">p. {src.page_number}</span>
                      )}
                    </div>
                    <div className="source-card-meta">
                      {src.document_name || "Unknown document"}
                    </div>
                    {src.chunk_id && (
                      <div className="source-card-meta">Chunk: {src.chunk_id}</div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {showImageSources && imageSources.length > 0 && (
              <div className="sources-grid">
                {imageSources.map((img, idx) => (
                  <ImageSourceCard
                    key={`${img.image_id || idx}`}
                    item={img}
                    onExpand={onExpandImage}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {message.llmProvider && (
          <div
            style={{
              marginTop: 8,
              fontSize: 11,
              color: "var(--color-text-muted)"
            }}
          >
            Provider: {message.llmProvider}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Chat() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const messagesEndRef = useRef(null);

  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState("");

  // Conversation history sidebar state
  const [conversations, setConversations] = useState([]);
  const [threadsLoading, setThreadsLoading] = useState(true);
  const [threadsError, setThreadsError] = useState("");

  // Active conversation state
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [messagesLoading, setMessagesLoading] = useState(false);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  // Modals
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [expandedImage, setExpandedImage] = useState(null);

  const loadConversations = useCallback(async () => {
    setThreadsLoading(true);
    setThreadsError("");
    try {
      const data = await chatService.listConversations();
      setConversations(Array.isArray(data?.conversations) ? data.conversations : []);
    } catch (err) {
      setThreadsError(err.friendlyMessage || "Failed to load conversations.");
    } finally {
      setThreadsLoading(false);
    }
  }, []);

  const openConversation = useCallback(
    async (targetId) => {
      if (!targetId) return;
      setMessagesLoading(true);
      try {
        const data = await chatService.getConversationMessages(targetId);
        const rows = Array.isArray(data?.messages) ? data.messages : [];
        const mapped = rows.map((m) => {
          const rawSources = Array.isArray(m.sources) ? m.sources : [];
          return {
            id: m.id,
            role: m.role,
            content: m.content,
            textSources: rawSources.filter((s) => s.source_type === "text"),
            imageSources: rawSources.filter((s) => s.source_type === "image")
          };
        });
        setConversationId(targetId);
        setMessages(mapped);
        setSearchParams({ conversationId: targetId }, { replace: true });
      } catch (err) {
        toast.error(err.friendlyMessage || "Could not load conversation.");
      } finally {
        setMessagesLoading(false);
      }
    },
    [setSearchParams]
  );

  useEffect(() => {
    let active = true;
    documentService
      .getDocuments()
      .then((data) => {
        if (!active) return;
        setDocuments(Array.isArray(data?.documents) ? data.documents : []);
      })
      .catch(() => {});

    loadConversations();

    const initialConvId = searchParams.get("conversationId");
    if (initialConvId) {
      openConversation(initialConvId);
    }

    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const selectedDoc = documents.find((d) => d.document_id === selectedDocId) || null;
  const userInitial = user?.email ? user.email.charAt(0).toUpperCase() : "U";

  const handleNewConversation = () => {
    if (sending) return;
    setConversationId(null);
    setMessages([]);
    setSearchParams({}, { replace: true });
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    setDeleting(true);
    try {
      await chatService.deleteConversation(deleteTarget.conversation_id);
      toast.success("Conversation deleted.");
      if (conversationId === deleteTarget.conversation_id) {
        setConversationId(null);
        setMessages([]);
        setSearchParams({}, { replace: true });
      }
      setDeleteTarget(null);
      await loadConversations();
    } catch (err) {
      toast.error(err.friendlyMessage || "Failed to delete conversation.");
    } finally {
      setDeleting(false);
    }
  };

  const handleSend = async (e) => {
    if (e) e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;

    const userMsg = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmed
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setSending(true);

    try {
      const data = await chatService.sendMessage({
        query: trimmed,
        document_id: selectedDocId || null,
        conversation_id: conversationId
      });

      if (data?.conversation_id) {
        setConversationId(data.conversation_id);
        setSearchParams({ conversationId: data.conversation_id }, { replace: true });
      }

      const assistantMsg = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: data?.answer || "",
        textSources: Array.isArray(data?.text_sources) ? data.text_sources : [],
        imageSources: Array.isArray(data?.image_sources) ? data.image_sources : [],
        llmProvider: data?.llm_provider || null
      };

      setMessages((prev) => [...prev, assistantMsg]);
      loadConversations();
    } catch (err) {
      const errMsg = err.friendlyMessage || "Failed to generate an answer.";
      toast.error(errMsg);
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: "assistant",
          error: true,
          content: errMsg
        }
      ]);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <div className="chat-workspace">
        {/* Conversation Sidebar */}
        <aside className="chat-threads-panel" aria-label="Saved conversations">
          <div className="chat-threads-header">
            <span style={{ fontWeight: 600, fontSize: 13 }}>Conversations</span>
            <button
              type="button"
              className="btn btn-secondary"
              style={{ height: 30, padding: "0 10px", fontSize: 12 }}
              onClick={handleNewConversation}
              disabled={sending}
            >
              <Plus size={13} />
              <span>New</span>
            </button>
          </div>

          <div className="chat-threads-list">
            {threadsLoading ? (
              <div className="loading-state" style={{ padding: 20 }}>
                <Loader2 size={18} className="spinner" />
                <span style={{ fontSize: 12 }}>Loading...</span>
              </div>
            ) : threadsError ? (
              <div className="error-state" style={{ padding: 16, fontSize: 12 }}>
                <AlertCircle size={16} />
                <span>{threadsError}</span>
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ height: 28, padding: "0 10px", fontSize: 12 }}
                  onClick={loadConversations}
                >
                  Retry
                </button>
              </div>
            ) : conversations.length === 0 ? (
              <div className="empty-state" style={{ padding: 20, fontSize: 12 }}>
                <MessageSquare size={18} />
                <span>No saved threads yet.</span>
              </div>
            ) : (
              conversations.map((conv) => (
                <div
                  key={conv.conversation_id}
                  className={`thread-item ${
                    conversationId === conv.conversation_id ? "is-active" : ""
                  }`}
                  onClick={() => !sending && openConversation(conv.conversation_id)}
                >
                  <div className="thread-item-main">
                    <div className="thread-item-title">
                      {getConversationLabel(conv)}
                    </div>
                    <div className="thread-item-meta">
                      {conv.message_count ?? 0} msgs &middot;{" "}
                      {formatShortDate(conv.updated_at || conv.created_at)}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="thread-delete-btn"
                    title="Delete conversation"
                    aria-label="Delete conversation"
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget(conv);
                    }}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Main Chat Panel */}
        <div className="card chat-layout">
          <div className="chat-toolbar">
            <div className="chat-toolbar-left">
              <select
                className="chat-doc-select"
                aria-label="Filter by document"
                value={selectedDocId}
                onChange={(e) => setSelectedDocId(e.target.value)}
                disabled={sending}
              >
                <option value="">All my documents</option>
                {documents.map((doc) => (
                  <option key={doc.document_id} value={doc.document_id}>
                    {doc.filename}
                  </option>
                ))}
              </select>

              {selectedDoc && (
                <span className="chat-doc-pill">
                  <FileText size={12} />
                  <span>{selectedDoc.filename}</span>
                  <button
                    type="button"
                    onClick={() => setSelectedDocId("")}
                    aria-label="Clear selected document"
                    disabled={sending}
                  >
                    <X size={12} />
                  </button>
                </span>
              )}
            </div>

            <button
              type="button"
              className="btn btn-secondary"
              style={{ height: 36, padding: "0 12px", fontSize: 13 }}
              onClick={handleNewConversation}
              disabled={sending}
            >
              <Plus size={15} />
              <span>New Conversation</span>
            </button>
          </div>

          <div className="chat-messages">
            {messagesLoading ? (
              <div className="loading-state" style={{ margin: "auto" }}>
                <Loader2 size={22} className="spinner" />
                <span>Loading conversation messages...</span>
              </div>
            ) : messages.length === 0 ? (
              <div className="chat-welcome">
                <span className="chat-welcome-icon">
                  <Sparkles size={22} />
                </span>
                <h2 style={{ fontSize: 18 }}>ContextIQ Assistant</h2>
                <p style={{ margin: 0, fontSize: 13 }}>
                  Every Answer, Backed by Context. Ask questions across your uploaded
                  PDFs and extracted diagrams, or pick an existing thread from the left
                  to continue.
                </p>
              </div>
            ) : (
              messages.map((msg) =>
                msg.role === "user" ? (
                  <div key={msg.id} className="chat-row is-user">
                    <div className="chat-bubble is-user">{msg.content}</div>
                    <span className="chat-avatar is-user" aria-hidden="true">
                      {userInitial}
                    </span>
                  </div>
                ) : (
                  <AssistantMessage
                    key={msg.id}
                    message={msg}
                    onExpandImage={setExpandedImage}
                  />
                )
              )
            )}

            {sending && (
              <div className="chat-row">
                <span className="chat-avatar is-assistant" aria-hidden="true">
                  <Sparkles size={15} />
                </span>
                <div
                  className="chat-bubble is-assistant"
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                    color: "var(--color-text-secondary)"
                  }}
                >
                  <Loader2 size={16} className="spinner" />
                  <span>Retrieving sources and generating grounded answer...</span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <div className="chat-composer">
            <form className="chat-composer-form" onSubmit={handleSend}>
              <textarea
                className="chat-textarea"
                rows={1}
                placeholder={
                  selectedDoc
                    ? `Ask about ${selectedDoc.filename}...`
                    : "Ask a question about your documents..."
                }
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                disabled={sending}
              />
              <button
                type="submit"
                className="btn btn-primary"
                style={{ height: 44, padding: "0 16px" }}
                disabled={sending || !input.trim()}
                aria-label="Send message"
              >
                {sending ? (
                  <Loader2 size={16} className="spinner" />
                ) : (
                  <Send size={16} />
                )}
                <span>Send</span>
              </button>
            </form>
          </div>
        </div>
      </div>

      {/* Delete Conversation Modal */}
      {deleteTarget && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="chat-delete-title"
          onClick={() => !deleting && setDeleteTarget(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3 id="chat-delete-title" className="modal-title">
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
              Delete this conversation and all saved messages permanently?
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

      {/* Expanded Image Preview Modal */}
      {expandedImage && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="image-expand-title"
          onClick={() => setExpandedImage(null)}
        >
          <div
            className="modal-card image-expand-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <div>
                <h3 id="image-expand-title" className="modal-title">
                  {expandedImage.item.document_name || "Extracted Image"}
                </h3>
                <div style={{ fontSize: 12, color: "var(--color-text-secondary)" }}>
                  {expandedImage.item.image_filename || ""}
                  {expandedImage.item.page_number != null
                    ? ` · Page ${expandedImage.item.page_number}`
                    : ""}
                </div>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setExpandedImage(null)}
                aria-label="Close image preview"
              >
                <X size={15} />
              </button>
            </div>

            <div className="image-expand-frame">
              <img
                src={expandedImage.objectUrl}
                alt={expandedImage.item.image_filename || "Expanded document image"}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}
