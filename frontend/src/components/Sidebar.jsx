import React from "react";

/**
 * Left sidebar containing the app title, New Chat button, session chat history,
 * and a button to toggle the Settings section.
 */
export default function Sidebar({
  conversations,
  activeId,
  onNewChat,
  onSelectChat,
  isSettingsOpen,
  onToggleSettings,
  isOpenMobile,
  onCloseMobile,
}) {
  return (
    <aside className={`sidebar ${isOpenMobile ? "sidebar-open" : ""}`}>
      <div className="sidebar-header">
        <span className="app-title">Deep Reason</span>
        <button
          type="button"
          className="mobile-close-btn"
          onClick={onCloseMobile}
          aria-label="Close sidebar"
        >
          Close
        </button>
      </div>

      <div className="sidebar-actions">
        <button
          type="button"
          className="btn btn-primary full-width"
          onClick={() => {
            onNewChat();
            onCloseMobile();
          }}
        >
          + New Chat
        </button>
      </div>

      <div className="history-section">
        <div className="section-label">Chat History</div>
        <ul className="history-list">
          {conversations.map((chat) => (
            <li key={chat.id}>
              <button
                type="button"
                className={`history-item ${chat.id === activeId && !isSettingsOpen ? "active" : ""}`}
                onClick={() => {
                  onSelectChat(chat.id);
                  onCloseMobile();
                }}
              >
                {chat.title}
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="sidebar-footer">
        <button
          type="button"
          className={`btn btn-secondary full-width ${isSettingsOpen ? "active-toggle" : ""}`}
          onClick={() => {
            onToggleSettings();
            onCloseMobile();
          }}
        >
          {isSettingsOpen ? "Back to Chat" : "Settings"}
        </button>
      </div>
    </aside>
  );
}
