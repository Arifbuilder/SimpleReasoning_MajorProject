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
 * Find the latest multi-agent outputs and their preceding user prompt in multiMessages.
 */
function findLatestMultiTurn(multiMessages) {
  for (let i = multiMessages.length - 1; i >= 0; i -= 1) {
    const msg = multiMessages[i];
    if (msg.role === "assistant" && msg.responses?.length > 0) {
      let promptText = "";
      let promptMessage = null;
      for (let j = i - 1; j >= 0; j -= 1) {
        if (multiMessages[j].role === "user") {
          promptText = multiMessages[j].content || "";
          promptMessage = multiMessages[j];
          break;
        }
      }
      return {
        responses: msg.responses,
        promptText,
        promptMessage,
      };
    }
  }
  return null;
}

/**
 * Main conversation view with 4 isolated mode tabs:
 * Chat, N-Agents Simultaneous, Best Solution (MCTS), and Image.
 */
export default function ChatWindow({
  chatMessages,
  multiMessages,
  imageMessages,
  bestSolutions,
  loadingMode,
  isMctsLoading,
  tabErrors,
  globalError,
  onDismissError,
  onSendMessage,
  onRunMcts,
  config,
  onOpenSettings,
}) {
  const [input, setInput] = useState("");
  const [mode, setMode] = useState("chat");
  const [pendingAttachments, setPendingAttachments] = useState([]);
  const [fileErrors, setFileErrors] = useState({});
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  const activeMessages =
    mode === "multi"
      ? multiMessages
      : mode === "image"
        ? imageMessages
        : chatMessages;

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "auto" });
  }, [activeMessages, bestSolutions, loadingMode, isMctsLoading, mode]);

  async function handleFileChange(event) {
    const files = Array.from(event.target.files || []);
    event.target.value = "";
    if (files.length === 0) return;

    setFileErrors((prev) => ({ ...prev, [mode]: "" }));
    try {
      const parsed = await Promise.all(files.map(readFileAsAttachment));
      setPendingAttachments((prev) => [...prev, ...parsed]);
    } catch (err) {
      setFileErrors((prev) => ({
        ...prev,
        [mode]: err.message || "Could not attach selected file.",
      }));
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
    if (loadingMode || isMctsLoading) return;

    if (mode === "best") {
      if (!trimmed) return;
      setInput("");
      setFileErrors((prev) => ({ ...prev, best: "" }));
      onRunMcts({ promptText: trimmed });
      return;
    }

    if (mode === "image") {
      if (!trimmed) return;
      setInput("");
      setFileErrors((prev) => ({ ...prev, image: "" }));
      onSendMessage(trimmed, [], "image");
      return;
    }

    if (!trimmed && pendingAttachments.length === 0) return;
    const attachmentsToSend = pendingAttachments;
    setInput("");
    setPendingAttachments([]);
    setFileErrors((prev) => ({ ...prev, [mode]: "" }));
    onSendMessage(trimmed, attachmentsToSend, mode);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitMessage();
    }
  }

  const slotCount = config?.multi_agents?.length || 3;
  const latestMulti = findLatestMultiTurn(multiMessages);

  const needsKey =
    config &&
    config.provider !== "ollama" &&
    !config.has_api_key;

  const busy = Boolean(loadingMode) || isMctsLoading;
  const canSend =
    !busy &&
    (mode === "image" || mode === "best"
      ? Boolean(input.trim())
      : Boolean(input.trim()) || pendingAttachments.length > 0);

  function renderEmptyTitle() {
    if (mode === "multi") return `${slotCount} Agents Simultaneous`;
    if (mode === "image") return "Image Generation";
    return "Deep Reason";
  }

  function renderEmptyDescription() {
    if (mode === "multi") {
      return `Send one prompt here to get ${slotCount} independent model answers side by side. When ready, switch to the Best Solution tab to run MCTS.`;
    }
    if (mode === "image") {
      return "Describe an image below to generate it with your configured Image Model.";
    }
    return "Single-agent chat. Send a message, image, or file below (separate from 3 Agents and Best Solution).";
  }

  return (
    <section className="chat-container">
      <div className="messages-scroll">
        <div className="messages-inner">
          {mode === "best" ? (
            <div className="best-solution-view">
              <div className="best-action-bar">
                <div className="best-action-info">
                  <strong>Best Solution (Monte Carlo Tree Search)</strong>
                  <span>
                    Evaluates {slotCount} model candidates via UCB1 Selection,
                    Refinement Expansion, Backpropagation, and Pruning.
                  </span>
                </div>
                {latestMulti && (
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={busy}
                    onClick={() =>
                      onRunMcts({
                        candidates: latestMulti.responses,
                        promptMessages: latestMulti.promptMessage
                          ? [
                              {
                                role: "user",
                                content: latestMulti.promptMessage.content || "",
                                attachments: (
                                  latestMulti.promptMessage.attachments || []
                                ).map(({ name, mime_type, data }) => ({
                                  name,
                                  mime_type,
                                  data,
                                })),
                              },
                            ]
                          : null,
                      })
                    }
                  >
                    {isMctsLoading
                      ? "Running MCTS..."
                      : `Find Best Solution from Latest ${slotCount}-Agent Output`}
                  </button>
                )}
              </div>

              {bestSolutions.length === 0 && !isMctsLoading ? (
                <div className="empty-state">
                  <h1>Best Solution</h1>
                  <p>
                    {latestMulti
                      ? `Click "Find Best Solution from Latest ${slotCount}-Agent Output" above to run MCTS on your multi-agent answers, or type a new question below.`
                      : `First ask a question in "${slotCount} Agents" mode and click the button here, or ask a question directly below to run all ${slotCount} models + MCTS.`}
                  </p>
                </div>
              ) : (
                bestSolutions.map((item) => (
                  <div key={item.id} className="message-row message-assistant">
                    <div className="best-meta-header">
                      <div className="message-role">
                        Best Solution — {item.winning_agent_name}
                      </div>
                      <div className="best-meta-badges">
                        <span>
                          {item.winning_provider} / {item.winning_model}
                        </span>
                        <span>Score: {item.winning_score.toFixed(2)}</span>
                      </div>
                    </div>

                    <div className="best-prompt-echo">
                      <strong>Question:</strong> {item.source_prompt}
                    </div>

                    <div className="message-content">{item.best_solution}</div>

                    {item.critique && (
                      <div className="best-critique">
                        <strong>Evaluator Note:</strong> {item.critique}
                      </div>
                    )}

                    <details className="mcts-trace-details">
                      <summary>
                        MCTS Reasoning Trace ({item.nodes_explored} nodes explored,{" "}
                        {item.iterations_run} iterations, {item.pruned_count} pruned)
                      </summary>
                      <div className="mcts-trace-body">
                        <div className="mcts-path-line">
                          Winning Path: {item.winning_path.join(" -> ")}
                        </div>
                        <ul className="mcts-nodes-list">
                          {item.trace.map((node) => (
                            <li
                              key={node.node_id}
                              className={`mcts-node-item ${
                                node.pruned ? "mcts-node-pruned" : ""
                              }`}
                            >
                              <div className="mcts-node-head">
                                <strong>
                                  [{node.node_id}] Depth {node.depth} — {node.agent_name}
                                </strong>
                                <span>
                                  {node.model ? `${node.provider}/${node.model} | ` : ""}
                                  Visits: {node.visits} | Avg Score:{" "}
                                  {node.average_score.toFixed(2)}
                                  {node.pruned ? ` | PRUNED (${node.prune_reason})` : ""}
                                </span>
                              </div>
                              {node.critique && (
                                <div className="mcts-node-critique">{node.critique}</div>
                              )}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </details>
                  </div>
                ))
              )}

              {isMctsLoading && (
                <div className="message-row message-assistant">
                  <div className="message-role">Best Solution (MCTS)</div>
                  <div className="message-content loading-text">
                    Running MCTS Selection, Expansion, Evaluation, Backpropagation, and Pruning...
                  </div>
                </div>
              )}
            </div>
          ) : activeMessages.length === 0 && loadingMode !== mode ? (
            <div className="empty-state">
              <h1>{renderEmptyTitle()}</h1>
              <p>{renderEmptyDescription()}</p>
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
            activeMessages.map((msg, index) => {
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
                        ? `Deep Reason (${msg.responses.length} Agents Simultaneous)`
                        : "Deep Reason"}
                  </div>

                  {msg.attachments?.length > 0 && (
                    <div className="message-attachments">
                      {msg.attachments.map((att, attIdx) => {
                        const src =
                          att.previewUrl || `data:${att.mime_type};base64,${att.data}`;
                        const promptForImage =
                          index > 0 && activeMessages[index - 1]?.role === "user"
                            ? activeMessages[index - 1].content
                            : "";
                        return att.mime_type.startsWith("image/") ? (
                          <div key={attIdx} className="message-image-wrap">
                            <img
                              className="message-image-preview"
                              src={src}
                              alt={att.name}
                            />
                            {msg.role === "assistant" && (
                              <div className="image-actions-row">
                                <a
                                  className="download-link"
                                  href={src}
                                  download={att.name}
                                >
                                  Download {att.name}
                                </a>
                                {promptForImage && (
                                  <button
                                    type="button"
                                    className="btn btn-secondary btn-small"
                                    disabled={busy}
                                    onClick={() =>
                                      onSendMessage(promptForImage, [], "image")
                                    }
                                  >
                                    Regenerate
                                  </button>
                                )}
                              </div>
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

          {loadingMode === mode && mode !== "best" && (
            <div className="message-row message-assistant">
              <div className="message-role">Deep Reason</div>
              <div className="message-content loading-text">
                {mode === "multi"
                  ? `Running ${slotCount} agents simultaneously...`
                  : mode === "image"
                    ? "Generating image..."
                    : "Thinking..."}
              </div>
            </div>
          )}

          {(fileErrors[mode] || tabErrors?.[mode] || globalError) && (
            <div className="chat-error" role="alert">
              <span className="chat-error-text">
                {fileErrors[mode] || tabErrors?.[mode] || globalError}
              </span>
              <button
                type="button"
                className="error-close-btn"
                onClick={() => {
                  setFileErrors((prev) => ({ ...prev, [mode]: "" }));
                  onDismissError?.(mode);
                }}
                aria-label="Close error message"
                title="Close"
              >
                ×
              </button>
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
                disabled={busy}
              >
                Chat{chatMessages.length > 0 ? ` (${Math.ceil(chatMessages.length / 2)})` : ""}
              </button>
              <button
                type="button"
                className={`mode-btn ${mode === "multi" ? "active" : ""}`}
                onClick={() => setMode("multi")}
                disabled={busy}
              >
                {slotCount} Agents{multiMessages.length > 0 ? ` (${Math.ceil(multiMessages.length / 2)})` : ""}
              </button>
              <button
                type="button"
                className={`mode-btn ${mode === "best" ? "active" : ""}`}
                onClick={() => setMode("best")}
                disabled={busy}
              >
                Best Solution{bestSolutions.length > 0 ? ` (${bestSolutions.length})` : ""}
              </button>
              <button
                type="button"
                className={`mode-btn ${mode === "image" ? "active" : ""}`}
                onClick={() => setMode("image")}
                disabled={busy}
              >
                Image{imageMessages.length > 0 ? ` (${Math.ceil(imageMessages.length / 2)})` : ""}
              </button>
            </div>
            {mode === "image" && (
              <span className="mode-hint">
                Generating with {config?.image_model || "configured image model"}
              </span>
            )}
            {mode === "multi" && (
              <span className="mode-hint">
                Separate {slotCount}-agent view (no auto-MCTS)
              </span>
            )}
            {mode === "best" && (
              <span className="mode-hint">
                MCTS finds and refines the single best solution
              </span>
            )}
          </div>

          {mode !== "image" && mode !== "best" && pendingAttachments.length > 0 && (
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
            {mode !== "image" && mode !== "best" && (
              <button
                type="button"
                className="btn btn-secondary attach-btn"
                onClick={() => fileInputRef.current?.click()}
                disabled={busy}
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
                    ? `Ask ${slotCount} agents simultaneously... (Enter to send)`
                    : mode === "best"
                      ? `Ask a new question for MCTS Best Solution... (Enter to run)`
                      : "Message Deep Reason... (Enter to send, Shift+Enter for new line)"
              }
              disabled={busy}
            />
            <button
              type="submit"
              className="btn btn-primary send-btn"
              disabled={!canSend}
            >
              {mode === "best" ? "Run MCTS" : "Send"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
