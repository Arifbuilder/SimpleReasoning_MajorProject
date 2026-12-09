import React, { useEffect, useState } from "react";
import { fetchConfig, runMctsSearch, saveConfig, sendChatMessage } from "./api/client";
import ChatWindow from "./components/ChatWindow";
import SettingsPanel from "./components/SettingsPanel";
import Sidebar from "./components/Sidebar";

const MODE_FIELD = {
  chat: "chatMessages",
  multi: "multiMessages",
  image: "imageMessages",
};

function createConversation() {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title: "New Chat",
    chatMessages: [],
    multiMessages: [],
    bestSolutions: [],
    imageMessages: [],
  };
}

export default function App() {
  const [conversations, setConversations] = useState([createConversation()]);
  const [activeId, setActiveId] = useState(conversations[0].id);
  const [config, setConfig] = useState(null);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [loadingMode, setLoadingMode] = useState(null);
  const [isMctsLoading, setIsMctsLoading] = useState(false);
  const [errorsByScope, setErrorsByScope] = useState({});
  const [globalError, setGlobalError] = useState("");
  const [isSidebarOpenMobile, setIsSidebarOpenMobile] = useState(false);

  useEffect(() => {
    fetchConfig()
      .then((data) => setConfig(data))
      .catch((err) => {
        setGlobalError(`Could not connect to backend: ${err.message}`);
      });
  }, []);

  function setTabError(chatId, mode, message) {
    const key = `${chatId}:${mode}`;
    setErrorsByScope((prev) => ({ ...prev, [key]: message }));
  }

  function clearTabError(chatId, mode) {
    const key = `${chatId}:${mode}`;
    setErrorsByScope((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
  }

  const activeConversation =
    conversations.find((c) => c.id === activeId) || conversations[0];

  function handleNewChat() {
    const fresh = createConversation();
    setConversations((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setIsSettingsOpen(false);
  }

  function handleSelectChat(chatId) {
    setActiveId(chatId);
    setIsSettingsOpen(false);
  }

  async function handleSaveConfig(payload) {
    const updated = await saveConfig(payload);
    setConfig(updated);
  }

  function serializeMessages(msgs) {
    return msgs.map((msg) => ({
      role: msg.role,
      content: msg.content || "",
      attachments: (msg.attachments || []).map(({ name, mime_type, data }) => ({
        name,
        mime_type,
        data,
      })),
    }));
  }

  async function handleSendMessage(text, attachments = [], mode = "chat") {
    const targetId = activeConversation.id;
    const field = MODE_FIELD[mode] || "chatMessages";
    const existingList = activeConversation[field] || [];

    const userMessage = {
      role: "user",
      content: text,
      attachments: mode === "image" ? [] : attachments,
      responses: [],
    };
    const updatedMessages = [...existingList, userMessage];

    setConversations((prev) =>
      prev.map((chat) => {
        if (chat.id !== targetId) return chat;
        const label = text || attachments[0]?.name || "New Chat";
        const nextTitle =
          chat.title === "New Chat"
            ? label.slice(0, 32) + (label.length > 32 ? "..." : "")
            : chat.title;
        return {
          ...chat,
          title: nextTitle,
          [field]: updatedMessages,
        };
      })
    );

    setLoadingMode(mode);
    clearTabError(targetId, mode);

    try {
      const payloadMessages = serializeMessages(updatedMessages);
      const response = await sendChatMessage(payloadMessages, config?.agent, mode);
      const multiResponses = response.responses || [];
      const fallbackText =
        multiResponses.length > 0
          ? multiResponses
              .map(
                (item) =>
                  `[${item.agent_name} - ${item.model}]: ${item.reply || item.error || "(empty)"}`
              )
              .join("\n\n")
          : response.reply;

      const assistantMessage = {
        role: "assistant",
        content: fallbackText,
        attachments: response.attachments || [],
        responses: multiResponses,
      };

      setConversations((prev) =>
        prev.map((chat) =>
          chat.id === targetId
            ? { ...chat, [field]: [...updatedMessages, assistantMessage] }
            : chat
        )
      );
    } catch (err) {
      setTabError(targetId, mode, err.message || "Failed to get response from AI.");
    } finally {
      setLoadingMode(null);
    }
  }

  async function handleRunMcts({ promptText = "", candidates = [], promptMessages = null } = {}) {
    const targetId = activeConversation.id;
    setIsMctsLoading(true);
    clearTabError(targetId, "best");

    try {
      let messagesForMcts = promptMessages;
      if (!messagesForMcts) {
        if (promptText.trim()) {
          messagesForMcts = [{ role: "user", content: promptText.trim(), attachments: [] }];
          setConversations((prev) =>
            prev.map((chat) => {
              if (chat.id !== targetId || chat.title !== "New Chat") return chat;
              return {
                ...chat,
                title:
                  promptText.trim().slice(0, 32) +
                  (promptText.trim().length > 32 ? "..." : ""),
              };
            })
          );
        } else {
          messagesForMcts = serializeMessages(activeConversation.multiMessages || []);
        }
      }

      const result = await runMctsSearch(messagesForMcts, candidates);
      const entry = {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        ...result,
      };

      setConversations((prev) =>
        prev.map((chat) =>
          chat.id === targetId
            ? { ...chat, bestSolutions: [...(chat.bestSolutions || []), entry] }
            : chat
        )
      );
    } catch (err) {
      setTabError(targetId, "best", err.message || "MCTS evaluation failed.");
    } finally {
      setIsMctsLoading(false);
    }
  }

  return (
    <div className="app-layout">
      <Sidebar
        conversations={conversations}
        activeId={activeConversation.id}
        onNewChat={handleNewChat}
        onSelectChat={handleSelectChat}
        isSettingsOpen={isSettingsOpen}
        onToggleSettings={() => setIsSettingsOpen((prev) => !prev)}
        isOpenMobile={isSidebarOpenMobile}
        onCloseMobile={() => setIsSidebarOpenMobile(false)}
      />

      <main className="main-panel">
        <header className="top-bar">
          <button
            type="button"
            className="btn btn-secondary mobile-menu-btn"
            onClick={() => setIsSidebarOpenMobile(true)}
          >
            Menu
          </button>
          <div className="top-bar-meta">
            {config ? (
              <span>
                Provider: <strong>{config.provider}</strong> | Model:{" "}
                <strong>{config.model}</strong> | Agent Slots:{" "}
                <strong>{config.multi_agents?.length || 0}</strong>
              </span>
            ) : (
              <span>Connecting to backend...</span>
            )}
          </div>
        </header>

        {isSettingsOpen ? (
          <SettingsPanel
            config={config}
            onSave={handleSaveConfig}
            onClose={() => setIsSettingsOpen(false)}
          />
        ) : (
          <ChatWindow
            chatMessages={activeConversation.chatMessages || []}
            multiMessages={activeConversation.multiMessages || []}
            imageMessages={activeConversation.imageMessages || []}
            bestSolutions={activeConversation.bestSolutions || []}
            loadingMode={loadingMode}
            isMctsLoading={isMctsLoading}
            tabErrors={{
              chat: errorsByScope[`${activeConversation.id}:chat`] || "",
              multi: errorsByScope[`${activeConversation.id}:multi`] || "",
              best: errorsByScope[`${activeConversation.id}:best`] || "",
              image: errorsByScope[`${activeConversation.id}:image`] || "",
            }}
            globalError={globalError}
            onDismissError={(tabMode) => {
              setGlobalError("");
              clearTabError(activeConversation.id, tabMode);
            }}
            onSendMessage={handleSendMessage}
            onRunMcts={handleRunMcts}
            config={config}
            onOpenSettings={() => setIsSettingsOpen(true)}
          />
        )}
      </main>
    </div>
  );
}
