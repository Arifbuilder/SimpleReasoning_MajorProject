import React, { useEffect, useRef, useState } from "react";

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ACCEPTED_FILES =
  "image/*,.pdf,.txt,.md,.csv,.json,.py,.js,.jsx,.ts,.tsx,.html,.css,.xml,.yaml,.yml,.log,.sql";

function inferMimeType(file) {
  if (file.type) return file.type;
  if (file.name.toLowerCase().endsWith(".pdf")) return "application/pdf";
  return "text/plain";
}

function readFileAsAttachment(file) {
  return new Promise((resolve, reject) => {
    if (file.size > MAX_FILE_BYTES) {
      reject(new Error(`"${file.name}" exceeds the 10 MB limit.`));
      return;
    }

    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      const base64Data = dataUrl.includes(",") ? dataUrl.split(",")[1] : "";
      const mimeType = inferMimeType(file);
      resolve({
        name: file.name,
        mime_type: mimeType,
        data: base64Data,
        previewUrl: mimeType.startsWith("image/") ? dataUrl : null,
      });
    };
    reader.onerror = () => reject(new Error(`Failed to read "${file.name}".`));
    reader.readAsDataURL(file);
  });
}

/**
 * Main conversation view displaying user/assistant messages (including 3-agent
 * side-by-side responses), attached images/files, loading indicator, and composer.
 */
export default function ChatWindow({
  messages,
  isLoading,
  error,
  onSendMessage,
  config,
  onOpenSettings,
}) {
  const [input, setInput] = useState("");
  const [mode, setMode] = useState("chat");
  const [pendingAttachments, setPendingAttachments] = useState([]);
  const [fileError, setFileError] = useState("");
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "auto" });
  }, [messages, isLoading]);

  async function handleFileChange(event) {
    const files = Array.from(event.target.files || []);
    event.target.value = "";
    if (files.length === 0) return;

    setFileError("");
    try {
      const parsed = await Promise.all(files.map(readFileAsAttachment));
      setPendingAttachments((prev) => [...prev, ...parsed]);
    } catch (err) {
      setFileError(err.message || "Could not attach selected file.");
    }
  }

  function removeAttachment(index) {
    setPendingAttachments((prev) => prev.filter((_, i) => i !== index));
  }

  function handleSubmit(event) {
    event.preventDefault();
    submitMessage();
  }

  function submitMessage() {
    const trimmed = input.trim();
    if (mode === "image") {
      if (!trimmed || isLoading) return;
      setInput("");
      setFileError("");
      onSendMessage(trimmed, [], "image");
      return;
    }

    if ((!trimmed && pendingAttachments.length === 0) || isLoading) return;
    const attachmentsToSend = pendingAttachments;
    setInput("");
    setPendingAttachments([]);
    setFileError("");
    onSendMessage(trimmed, attachmentsToSend, mode);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitMessage();
    }
  }

  const needsKey =
    config &&
    config.provider !== "ollama" &&
    !config.has_api_key;

  const canSend =
    !isLoading &&
    (mode === "image"
      ? Boolean(input.trim())
      : Boolean(input.trim()) || pendingAttachments.length > 0);

  return (
    <section className="chat-container">
      <div className="messages-scroll">
        <div className="messages-inner">
          {messages.length === 0 ? (
            <div className="empty-state">
              <h1>Deep Reason</h1>
              <p>
                Stage 1 chatbot foundation. Use <strong>Chat</strong> for a single
                assistant, <strong>3 Agents</strong> for simultaneous multi-model
                perspectives, or <strong>Image</strong> to generate images.
              </p>
              {needsKey && (
                <p className="setup-notice">
                  No API key is configured yet.{" "}
                  <button
                    type="button"
                    className="link-button"
                    onClick={onOpenSettings}
                  >
                    Open Settings
                  </button>{" "}
                  to add your API key.
                </p>
              )}
            </div>
          ) : (
            messages.map((msg, index) => {
              const isMultiReply = msg.role === "assistant" && msg.responses?.length > 0;
              return (
                <div
                  key={index}
                  className={`message-row ${
                    msg.role === "user" ? "message-user" : "message-assistant"
                  } ${isMultiReply ? "message-row-multi" : ""}`}
                >
                  <div className="message-role">
                    {msg.role === "user"
                      ? "You"
                      : isMultiReply
                        ? "Deep Reason (3 Agents Simultaneous)"
                        : "Deep Reason"}
                  </div>

                  {msg.attachments?.length > 0 && (
                    <div className="message-attachments">
                      {msg.attachments.map((att, attIdx) => {
                        const src =
                          att.previewUrl || `data:${att.mime_type};base64,${att.data}`;
                        return att.mime_type.startsWith("image/") ? (
                          <div key={attIdx} className="message-image-wrap">
                            <img
                              className="message-image-preview"
                              src={src}
                              alt={att.name}
                            />
                            {msg.role === "assistant" && (
                              <a
                                className="download-link"
                                href={src}
                                download={att.name}
                              >
                                Download {att.name}
                              </a>
                            )}
                          </div>
                        ) : (
                          <div key={attIdx} className="message-file-badge">
                            File: {att.name}
                          </div>
                        );
                      })}
                    </div>
                  )}

                  {isMultiReply ? (
                    <div className="multi-replies-grid">
                      {msg.responses.map((item) => (
                        <div key={item.agent_id} className="multi-reply-col">
                          <div className="multi-reply-header">
                            <span className="multi-reply-name">{item.agent_name}</span>
                            <span className="multi-reply-meta">
                              {item.provider} / {item.model || "no model"}
                            </span>
                          </div>
                          {item.error ? (
                            <div className="multi-reply-error">{item.error}</div>
                          ) : (
                            <div className="message-content">{item.reply}</div>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    msg.content && <div className="message-content">{msg.content}</div>
                  )}
                </div>
              );
            })
          )}

          {isLoading && (
            <div className="message-row message-assistant">
              <div className="message-role">Deep Reason</div>
              <div className="message-content loading-text">
                {mode === "multi"
                  ? "Running 3 agents simultaneously..."
                  : "Thinking..."}
              </div>
            </div>
          )}

          {(fileError || error) && (
            <div className="chat-error" role="alert">
              {fileError || error}
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      <form className="composer-bar" onSubmit={handleSubmit}>
        <div className="composer-wrap">
          <div className="mode-row">
            <div className="mode-toggle" role="group" aria-label="Message mode">
              <button
                type="button"
                className={`mode-btn ${mode === "chat" ? "active" : ""}`}
                onClick={() => setMode("chat")}
                disabled={isLoading}
              >
                Chat
              </button>
              <button
                type="button"
                className={`mode-btn ${mode === "multi" ? "active" : ""}`}
                onClick={() => setMode("multi")}
                disabled={isLoading}
              >
                3 Agents
              </button>
              <button
                type="button"
                className={`mode-btn ${mode === "image" ? "active" : ""}`}
                onClick={() => setMode("image")}
                disabled={isLoading}
              >
                Image
              </button>
            </div>
            {mode === "image" && (
              <span className="mode-hint">
                Generating with {config?.image_model || "configured image model"}
              </span>
            )}
            {mode === "multi" && (
              <span className="mode-hint">
                Same prompt sent simultaneously to 3 configurable agents (adjust in Settings)
              </span>
            )}
          </div>

          {mode !== "image" && pendingAttachments.length > 0 && (
            <div className="pending-attachments">
              {pendingAttachments.map((att, index) => (
                <div key={index} className="attachment-chip">
                  {att.previewUrl && (
                    <img
                      src={att.previewUrl}
                      alt={att.name}
                      className="chip-thumb"
                    />
                  )}
                  <span className="chip-name">{att.name}</span>
                  <button
                    type="button"
                    className="chip-remove"
                    onClick={() => removeAttachment(index)}
                    aria-label={`Remove ${att.name}`}
                  >
                    x
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="composer-inner">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={ACCEPTED_FILES}
              onChange={handleFileChange}
              style={{ display: "none" }}
            />
            {mode !== "image" && (
              <button
                type="button"
                className="btn btn-secondary attach-btn"
                onClick={() => fileInputRef.current?.click()}
                disabled={isLoading}
                title="Attach image or file"
              >
                Attach
              </button>
            )}
            <textarea
              className="composer-input"
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                mode === "image"
                  ? "Describe the image you want to generate... (Enter to send)"
                  : mode === "multi"
                    ? "Ask 3 agents simultaneously... (Enter to send)"
                    : "Message Deep Reason... (Enter to send, Shift+Enter for new line)"
              }
              disabled={isLoading}
            />
            <button
              type="submit"
              className="btn btn-primary send-btn"
              disabled={!canSend}
            >
              Send
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
