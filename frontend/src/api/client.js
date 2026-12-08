/**
 * Minimal HTTP client for communicating with the Deep Reason FastAPI backend.
 * All requests go to `/api/...` which Vite proxies to `http://127.0.0.1:8000`.
 */

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message = data.detail || `Request failed with status ${response.status}`;
    throw new Error(message);
  }

  return data;
}

export function fetchConfig() {
  return requestJson("/api/config");
}

export function saveConfig(payload) {
  return requestJson("/api/config", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchProviderModels(payload) {
  return requestJson("/api/models", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function sendChatMessage(messages, agent, mode = "chat") {
  return requestJson("/api/chat", {
    method: "POST",
    body: JSON.stringify({ messages, agent, mode }),
  });
}

export function runMctsSearch(messages, candidates = []) {
  return requestJson("/api/mcts", {
    method: "POST",
    body: JSON.stringify({ messages, candidates }),
  });
}
