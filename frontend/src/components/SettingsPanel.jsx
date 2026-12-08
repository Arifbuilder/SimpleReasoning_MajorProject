import React, { useEffect, useState } from "react";
import { fetchProviderModels } from "../api/client";

/**
 * Settings section for configuring the primary LLM provider, model, API key,
 * active agent, and the 3 independent agent slots used in 3-Agent Simultaneous mode.
 */
export default function SettingsPanel({ config, onSave, onClose }) {
  const [provider, setProvider] = useState(config?.provider || "gemini");
  const [model, setModel] = useState(config?.model || "gemini-3.5-flash-lite");
  const [imageModel, setImageModel] = useState(
    config?.image_model || "gemini-3.1-flash-image-preview"
  );
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState(config?.base_url || "");
  const [agent, setAgent] = useState(config?.agent || "chatbot");
  const [fetchedModels, setFetchedModels] = useState([]);
  const [isFetchingModels, setIsFetchingModels] = useState(false);

  const [multiAgents, setMultiAgents] = useState([]);
  const [slotModels, setSlotModels] = useState({});
  const [slotFetching, setSlotFetching] = useState({});

  const [isSaving, setIsSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    if (!config) return;
    setProvider(config.provider);
    setModel(config.model);
    setImageModel(config.image_model ?? "");
    setBaseUrl(config.base_url ?? "");
    setAgent(config.agent);
    setMultiAgents(
      (config.multi_agents || []).map((slot) => ({
        ...slot,
        api_key: "",
      }))
    );
  }, [config]);

  const providers = config?.providers || [];
  const agents = config?.agents || [];
  const selectedProviderMeta = providers.find((p) => p.id === provider);
  const requiresApiKey = selectedProviderMeta ? selectedProviderMeta.requires_api_key : true;
  const editableBaseUrl = selectedProviderMeta ? selectedProviderMeta.editable_base_url : false;

  function handleProviderChange(nextProvider) {
    setProvider(nextProvider);
    setFetchedModels([]);
    setStatusMessage("");
    setErrorMessage("");
    const meta = providers.find((p) => p.id === nextProvider);
    if (meta) {
      setModel(meta.default_model || "");
      setImageModel(meta.default_image_model || "");
      setBaseUrl(meta.default_base_url || "");
    }
  }

  async function handleFetchModels() {
    setIsFetchingModels(true);
    setStatusMessage("");
    setErrorMessage("");

    try {
      const result = await fetchProviderModels({
        provider,
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
      });
      const models = result.models || [];
      setFetchedModels(models);
      if (models.length === 0) {
        setErrorMessage("No models were returned by this provider.");
      } else {
        const chatModels = models.filter((item) => item.chat_supported);
        const disabledCount = models.length - chatModels.length;
        setStatusMessage(
          disabledCount > 0
            ? `Loaded ${chatModels.length} chat model(s) (${disabledCount} non-chat shown disabled).`
            : `Loaded ${chatModels.length} available model(s).`
        );
        if (!model.trim() && chatModels.length > 0) {
          setModel(chatModels[0].id);
        }
      }
    } catch (err) {
      setFetchedModels([]);
      setErrorMessage(err.message || "Failed to fetch models.");
    } finally {
      setIsFetchingModels(false);
    }
  }

  function updateSlot(index, patch) {
    setMultiAgents((prev) =>
      prev.map((slot, idx) => (idx === index ? { ...slot, ...patch } : slot))
    );
  }

  function handleSlotProviderChange(index, nextProvider) {
    const meta = providers.find((p) => p.id === nextProvider);
    const slotId = multiAgents[index]?.id;
    if (slotId) {
      setSlotModels((prev) => ({ ...prev, [slotId]: [] }));
    }
    updateSlot(index, {
      provider: nextProvider,
      model: meta?.default_model || "",
      base_url: meta?.default_base_url || "",
      api_key: "",
    });
  }

  async function handleFetchSlotModels(index) {
    const slot = multiAgents[index];
    if (!slot) return;
    setSlotFetching((prev) => ({ ...prev, [slot.id]: true }));
    setStatusMessage("");
    setErrorMessage("");

    try {
      // Allow slot to reuse the typed main API key if using the same provider
      const fallbackTypedKey =
        slot.provider === provider && apiKey.trim() ? apiKey.trim() : null;
      const result = await fetchProviderModels({
        provider: slot.provider,
        api_key: slot.api_key?.trim() || fallbackTypedKey,
        base_url: slot.base_url?.trim() || null,
      });
      const models = result.models || [];
      setSlotModels((prev) => ({ ...prev, [slot.id]: models }));
      const chatModels = models.filter((item) => item.chat_supported);
      if (models.length === 0) {
        setErrorMessage(`No models returned for ${slot.name}.`);
      } else {
        setStatusMessage(`Loaded ${chatModels.length} chat model(s) for ${slot.name}.`);
        if (!slot.model.trim() && chatModels.length > 0) {
          updateSlot(index, { model: chatModels[0].id });
        }
      }
    } catch (err) {
      setErrorMessage(`${slot.name}: ${err.message || "Failed to fetch models."}`);
    } finally {
      setSlotFetching((prev) => ({ ...prev, [slot.id]: false }));
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setIsSaving(true);
    setStatusMessage("");
    setErrorMessage("");

    try {
      await onSave({
        provider,
        model: model.trim(),
        image_model: imageModel.trim(),
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
        agent,
        multi_agents: multiAgents.map((slot) => ({
          id: slot.id,
          name: slot.name.trim() || slot.id,
          provider: slot.provider,
          model: slot.model.trim(),
          base_url: slot.base_url?.trim() || null,
          api_key: slot.api_key?.trim() || null,
          system_prompt: slot.system_prompt || "",
        })),
      });
      setApiKey("");
      setStatusMessage("Configuration saved on backend.");
    } catch (err) {
      setErrorMessage(err.message || "Failed to save configuration.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="settings-container" aria-label="Settings">
      <div className="settings-inner settings-wide">
        <div className="settings-header">
          <h2>Settings</h2>
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Done
          </button>
        </div>

        <form className="settings-form" onSubmit={handleSubmit}>
          <h3 className="settings-section-title">Primary Chat &amp; Image Configuration</h3>

          <div className="form-group">
            <label htmlFor="provider-select">AI Provider</label>
            <select
              id="provider-select"
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value)}
            >
              {providers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
            {!editableBaseUrl && selectedProviderMeta?.default_base_url && (
              <span className="field-hint">
                Endpoint: {selectedProviderMeta.default_base_url}
              </span>
            )}
          </div>

          {editableBaseUrl && (
            <div className="form-group">
              <label htmlFor="base-url-input">
                {provider === "ollama" ? "Ollama Base URL" : "API Base URL"}
              </label>
              <input
                id="base-url-input"
                type="text"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder={selectedProviderMeta?.default_base_url || "https://..."}
                required
              />
            </div>
          )}

          {requiresApiKey ? (
            <div className="form-group">
              <label htmlFor="api-key-input">API Key</label>
              <input
                id="api-key-input"
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={
                  config?.has_api_key && config?.provider === provider
                    ? `Saved (${config.masked_api_key}) — enter to replace`
                    : "Enter API key"
                }
                autoComplete="off"
              />
              <span className="field-hint">
                Stored only in backend memory/env. Saved provider keys are automatically shared across agents using the same provider.
              </span>
            </div>
          ) : (
            <div className="form-group">
              <span className="field-hint">
                Local Ollama models do not require an API key.
              </span>
            </div>
          )}

          <div className="form-group">
            <div className="label-with-action">
              <label htmlFor="model-input">Chat Model Name</label>
              <button
                type="button"
                className="btn btn-secondary btn-small"
                onClick={handleFetchModels}
                disabled={isFetchingModels}
              >
                {isFetchingModels ? "Fetching..." : "Fetch Models"}
              </button>
            </div>

            {fetchedModels.length > 0 && (
              <select
                aria-label="Select fetched chat model"
                value={
                  fetchedModels.some((item) => item.id === model && item.chat_supported)
                    ? model
                    : ""
                }
                onChange={(e) => {
                  if (e.target.value) setModel(e.target.value);
                }}
              >
                <option value="">
                  Choose from {fetchedModels.filter((item) => item.chat_supported).length} working chat models...
                </option>
                {fetchedModels.map((item) => (
                  <option
                    key={item.id}
                    value={item.id}
                    disabled={!item.chat_supported}
                  >
                    {item.label}
                  </option>
                ))}
              </select>
            )}

            <input
              id="model-input"
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="e.g. gemini-3.5-flash-lite or openai/gpt-oss-120b"
              required
            />
          </div>

          {requiresApiKey && (
            <div className="form-group">
              <label htmlFor="image-model-input">Image Model Name (Optional)</label>
              {fetchedModels.length > 0 && (
                <select
                  aria-label="Select fetched image model"
                  value={
                    fetchedModels.some(
                      (item) => item.id === imageModel && item.image_supported
                    )
                      ? imageModel
                      : ""
                  }
                  onChange={(e) => {
                    if (e.target.value) setImageModel(e.target.value);
                  }}
                >
                  <option value="">Select from fetched image models...</option>
                  {fetchedModels.map((item) => (
                    <option
                      key={item.id}
                      value={item.id}
                      disabled={!item.image_supported}
                    >
                      {item.image_supported
                        ? item.id
                        : `${item.id} (Not an image model)`}
                    </option>
                  ))}
                </select>
              )}
              <input
                id="image-model-input"
                type="text"
                value={imageModel}
                onChange={(e) => setImageModel(e.target.value)}
                placeholder="e.g. gemini-3.1-flash-image-preview or gpt-image-1"
              />
              <span className="field-hint">
                Used when Image mode is selected in the chat bar.
              </span>
            </div>
          )}

          <div className="form-group">
            <label htmlFor="agent-select">Active AI Agent (Single-Agent Chat)</label>
            <select
              id="agent-select"
              value={agent}
              onChange={(e) => setAgent(e.target.value)}
            >
              {agents.map((item) => (
                <option key={item.id} value={item.id} disabled={!item.enabled}>
                  {item.name}
                </option>
              ))}
            </select>
            <span className="field-hint">
              Generator and Evaluator agents will be unlocked in later stages.
            </span>
          </div>

          <hr className="settings-divider" />

          <div className="multi-settings-header">
            <h3 className="settings-section-title">3-Agent Simultaneous Configuration</h3>
            <span className="field-hint">
              Adjust each agent independently. You can use 3 different models on 1 API key (e.g., 3 Gemini or 3 Groq models) or mix providers.
            </span>
          </div>

          <div className="agent-slots-list">
            {multiAgents.map((slot, index) => {
              const slotMeta = providers.find((p) => p.id === slot.provider);
              const slotRequiresKey = slotMeta ? slotMeta.requires_api_key : true;
              const slotEditableUrl = slotMeta ? slotMeta.editable_base_url : false;
              const modelsForSlot = slotModels[slot.id] || [];
              const isFetchingSlot = Boolean(slotFetching[slot.id]);

              return (
                <div key={slot.id} className="agent-slot-box">
                  <div className="agent-slot-title">Agent Slot {index + 1}</div>

                  <div className="slot-grid">
                    <div className="form-group">
                      <label htmlFor={`${slot.id}-name`}>Agent Name</label>
                      <input
                        id={`${slot.id}-name`}
                        type="text"
                        value={slot.name}
                        onChange={(e) => updateSlot(index, { name: e.target.value })}
                        required
                      />
                    </div>

                    <div className="form-group">
                      <label htmlFor={`${slot.id}-provider`}>Provider</label>
                      <select
                        id={`${slot.id}-provider`}
                        value={slot.provider}
                        onChange={(e) => handleSlotProviderChange(index, e.target.value)}
                      >
                        {providers.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {slotEditableUrl && (
                    <div className="form-group">
                      <label htmlFor={`${slot.id}-url`}>Base URL</label>
                      <input
                        id={`${slot.id}-url`}
                        type="text"
                        value={slot.base_url}
                        onChange={(e) => updateSlot(index, { base_url: e.target.value })}
                        placeholder={slotMeta?.default_base_url || "http://..."}
                      />
                    </div>
                  )}

                  {slotRequiresKey && (
                    <div className="form-group">
                      <label htmlFor={`${slot.id}-key`}>API Key (Optional Override)</label>
                      <input
                        id={`${slot.id}-key`}
                        type="password"
                        value={slot.api_key || ""}
                        onChange={(e) => updateSlot(index, { api_key: e.target.value })}
                        placeholder={
                          slot.has_api_key
                            ? `Using saved key (${slot.masked_api_key}) — optional override`
                            : "Enter API key for this provider"
                        }
                        autoComplete="off"
                      />
                    </div>
                  )}

                  <div className="form-group">
                    <div className="label-with-action">
                      <label htmlFor={`${slot.id}-model`}>Model Name</label>
                      <button
                        type="button"
                        className="btn btn-secondary btn-small"
                        onClick={() => handleFetchSlotModels(index)}
                        disabled={isFetchingSlot}
                      >
                        {isFetchingSlot ? "Fetching..." : "Fetch Models"}
                      </button>
                    </div>

                    {modelsForSlot.length > 0 && (
                      <select
                        aria-label={`Select fetched model for ${slot.name}`}
                        value={
                          modelsForSlot.some(
                            (item) => item.id === slot.model && item.chat_supported
                          )
                            ? slot.model
                            : ""
                        }
                        onChange={(e) => {
                          if (e.target.value) updateSlot(index, { model: e.target.value });
                        }}
                      >
                        <option value="">
                          Choose from {modelsForSlot.filter((item) => item.chat_supported).length} working chat models...
                        </option>
                        {modelsForSlot.map((item) => (
                          <option
                            key={item.id}
                            value={item.id}
                            disabled={!item.chat_supported}
                          >
                            {item.label}
                          </option>
                        ))}
                      </select>
                    )}

                    <input
                      id={`${slot.id}-model`}
                      type="text"
                      value={slot.model}
                      onChange={(e) => updateSlot(index, { model: e.target.value })}
                      placeholder="Model ID"
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor={`${slot.id}-prompt`}>
                      System Prompt / Perspective
                    </label>
                    <textarea
                      id={`${slot.id}-prompt`}
                      rows={2}
                      value={slot.system_prompt}
                      onChange={(e) =>
                        updateSlot(index, { system_prompt: e.target.value })
                      }
                      placeholder="Describe how this agent should think and answer..."
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={isSaving}>
              {isSaving ? "Saving..." : "Save Configuration"}
            </button>
          </div>

          {statusMessage && <p className="status-success">{statusMessage}</p>}
          {errorMessage && <p className="status-error">{errorMessage}</p>}
        </form>
      </div>
    </section>
  );
}
