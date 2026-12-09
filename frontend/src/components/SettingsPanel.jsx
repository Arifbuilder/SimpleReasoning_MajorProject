import React, { useEffect, useState } from "react";
import { fetchProviderModels } from "../api/client";

/**
 * Clean, expandable Settings panel:
 * Keeps all major groups (Single-Agent, Image Generation, Multi-Agent Slots, MCTS)
 * collapsed behind small expandable buttons so the UI stays uncluttered.
 */
export default function SettingsPanel({ config, onSave, onClose }) {
  const [provider, setProvider] = useState(config?.provider || "nvidia");
  const [model, setModel] = useState(config?.model || "minimaxai/minimax-m3.1-flash");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState(config?.base_url || "");
  const [agent, setAgent] = useState(config?.agent || "chatbot");

  const [imageProvider, setImageProvider] = useState(config?.image_provider || "");
  const [imageModel, setImageModel] = useState(
    config?.image_model || "gemini-3.1-flash-image-preview"
  );
  const [imageBaseUrl, setImageBaseUrl] = useState(config?.image_base_url || "");
  const [imageApiKey, setImageApiKey] = useState("");

  const [fetchedModels, setFetchedModels] = useState([]);
  const [isFetchingModels, setIsFetchingModels] = useState(false);

  const [multiAgents, setMultiAgents] = useState([]);
  const [slotModels, setSlotModels] = useState({});
  const [slotFetching, setSlotFetching] = useState({});

  const [evaluatorProvider, setEvaluatorProvider] = useState(
    config?.evaluator_provider || ""
  );
  const [evaluatorModel, setEvaluatorModel] = useState(config?.evaluator_model || "");
  const [mctsIterations, setMctsIterations] = useState(config?.mcts_iterations ?? 4);
  const [mctsMaxDepth, setMctsMaxDepth] = useState(config?.mcts_max_depth ?? 2);
  const [mctsExploration, setMctsExploration] = useState(
    config?.mcts_exploration ?? 1.41
  );
  const [mctsPruneThreshold, setMctsPruneThreshold] = useState(
    config?.mcts_prune_threshold ?? 0.4
  );

  // Collapsible UI state — everything starts clean and compact
  const [openSections, setOpenSections] = useState({
    single: false,
    image: false,
    multi: false,
    mcts: false,
  });
  const [openSlots, setOpenSlots] = useState({});

  const [isSaving, setIsSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    if (!config) return;
    setProvider(config.provider);
    setModel(config.model);
    setBaseUrl(config.base_url ?? "");
    setAgent(config.agent);
    setImageProvider(config.image_provider || "");
    setImageModel(config.image_model ?? "");
    setImageBaseUrl(config.image_base_url ?? "");
    setMultiAgents(
      (config.multi_agents || []).map((slot) => ({
        ...slot,
        api_key: "",
      }))
    );
    setEvaluatorProvider(config.evaluator_provider || "");
    setEvaluatorModel(config.evaluator_model || "");
    setMctsIterations(config.mcts_iterations ?? 4);
    setMctsMaxDepth(config.mcts_max_depth ?? 2);
    setMctsExploration(config.mcts_exploration ?? 1.41);
    setMctsPruneThreshold(config.mcts_prune_threshold ?? 0.4);
  }, [config]);

  const providers = config?.providers || [];
  const agents = config?.agents || [];
  const selectedProviderMeta = providers.find((p) => p.id === provider);
  const requiresApiKey = selectedProviderMeta ? selectedProviderMeta.requires_api_key : true;
  const editableBaseUrl = selectedProviderMeta ? selectedProviderMeta.editable_base_url : false;

  const effectiveImgProvider = imageProvider || provider;
  const imgProviderMeta = providers.find((p) => p.id === effectiveImgProvider);
  const imageModelOptions = Array.from(
    new Set([
      ...(imgProviderMeta?.known_image_models || []),
      ...fetchedModels
        .filter(() => effectiveImgProvider === provider)
        .filter((item) => item.image_supported)
        .map((item) => item.id),
    ])
  );

  function toggleSection(key) {
    setOpenSections((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function toggleSlot(slotId) {
    setOpenSlots((prev) => ({ ...prev, [slotId]: !prev[slotId] }));
  }

  function handleProviderChange(nextProvider) {
    setProvider(nextProvider);
    setFetchedModels([]);
    setStatusMessage("");
    setErrorMessage("");
    const meta = providers.find((p) => p.id === nextProvider);
    if (meta) {
      setModel(meta.default_model || "");
      setBaseUrl(meta.default_base_url || "");
      if (!imageProvider) {
        setImageModel(meta.default_image_model || "");
      }
    }
  }

  function handleImageProviderChange(nextImgProvider) {
    setImageProvider(nextImgProvider);
    const effective = nextImgProvider || provider;
    const meta = providers.find((p) => p.id === effective);
    if (meta) {
      setImageModel(meta.default_image_model || "");
      if (meta.id !== "cloudflare") {
        setImageBaseUrl(meta.default_base_url || "");
      }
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

  function handleAddSlot() {
    const nextNum = multiAgents.length + 1;
    const newId = `agent_${Date.now()}`;
    const meta = providers.find((p) => p.id === provider);
    setMultiAgents((prev) => [
      ...prev,
      {
        id: newId,
        name: `Agent ${nextNum}`,
        provider,
        model: model || meta?.default_model || "",
        base_url: baseUrl || meta?.default_base_url || "",
        api_key: "",
        system_prompt: `You are Agent ${nextNum}. Provide a well-reasoned, distinct perspective on the user's question.`,
        has_api_key: false,
        masked_api_key: "",
      },
    ]);
    setOpenSections((prev) => ({ ...prev, multi: true }));
    setOpenSlots((prev) => ({ ...prev, [newId]: true }));
  }

  function handleRemoveSlot(index) {
    if (multiAgents.length <= 1) return;
    setMultiAgents((prev) => prev.filter((_, idx) => idx !== index));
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
        image_provider: imageProvider,
        image_model: imageModel.trim(),
        image_base_url: imageBaseUrl.trim(),
        api_key: apiKey.trim() || null,
        image_api_key: imageApiKey.trim() || null,
        base_url: baseUrl.trim() || null,
        agent,
        evaluator_provider: evaluatorProvider,
        evaluator_model: evaluatorModel.trim(),
        mcts_iterations: Number(mctsIterations) || 4,
        mcts_max_depth: Number(mctsMaxDepth) || 2,
        mcts_exploration: Number(mctsExploration) || 1.41,
        mcts_prune_threshold: Number(mctsPruneThreshold),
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
      setImageApiKey("");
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
          {config && (
            <div className="defaults-summary-box">
              <div className="defaults-summary-title">Active Defaults</div>
              <div className="defaults-summary-row">
                <span>
                  <strong>One-Agent:</strong> {config.provider} / {config.model} (Key:{" "}
                  {config.has_api_key ? config.masked_api_key : "not set"})
                </span>
              </div>
              <div className="defaults-summary-row">
                <span>
                  <strong>Image Mode:</strong> {config.image_provider || config.provider} /{" "}
                  {config.image_model || "unset"} (Key:{" "}
                  {config.image_has_api_key ? config.image_masked_api_key : "not set"})
                </span>
              </div>
              <div className="defaults-summary-row">
                <strong>Multi-Agent Models ({(config.multi_agents || []).length}):</strong>
                <ul className="defaults-agents-list">
                  {(config.multi_agents || []).map((slot) => (
                    <li key={slot.id}>
                      {slot.name}: {slot.provider} / {slot.model || "unset"} (Key:{" "}
                      {slot.has_api_key ? slot.masked_api_key : "not set"})
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {/* 1. Single-Agent Configuration */}
          <div className="accordion-card">
            <button
              type="button"
              className="accordion-trigger"
              onClick={() => toggleSection("single")}
              aria-expanded={openSections.single}
            >
              <span className="accordion-title">
                {openSections.single ? "[-]" : "[+]"} One-Agent (Single Chat)
              </span>
              <span className="accordion-summary">
                {provider} / {model || "unset"}
              </span>
            </button>

            {openSections.single && (
              <div className="accordion-body">
                <div className="form-group">
                  <label htmlFor="provider-select">AI Provider</label>
                  <select
                    id="provider-select"
                    value={provider}
                    onChange={(e) => handleProviderChange(e.target.value)}
                  >
                    {providers
                      .filter((item) => item.id !== "cloudflare")
                      .map((item) => (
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
                      {config?.has_api_key && config?.provider === provider
                        ? `Active saved key: ${config.masked_api_key} (leave blank to keep it). `
                        : ""}
                      Stored only in backend memory/.env and shared across agents using the same provider.
                    </span>
                  </div>
                ) : (
                  <span className="field-hint">
                    Local Ollama models do not require an API key.
                  </span>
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
                        fetchedModels.some(
                          (item) => item.id === model && item.chat_supported
                        )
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
                    placeholder="e.g. minimaxai/minimax-m3.1-flash or gemini-3.5-flash-lite"
                    required
                  />
                  {selectedProviderMeta?.default_model && (
                    <span className="field-hint">
                      Provider default model: {selectedProviderMeta.default_model}
                    </span>
                  )}
                </div>

                <div className="form-group">
                  <label htmlFor="agent-select">Active AI Agent</label>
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
                </div>
              </div>
            )}
          </div>

          {/* 2. Image Generation Configuration */}
          <div className="accordion-card">
            <button
              type="button"
              className="accordion-trigger"
              onClick={() => toggleSection("image")}
              aria-expanded={openSections.image}
            >
              <span className="accordion-title">
                {openSections.image ? "[-]" : "[+]"} Image Generation
              </span>
              <span className="accordion-summary">
                {effectiveImgProvider} / {imageModel || "unset"}
              </span>
            </button>

            {openSections.image && (
              <div className="accordion-body">
                <div className="form-group">
                  <label htmlFor="image-provider-select">Image Provider</label>
                  <select
                    id="image-provider-select"
                    value={imageProvider}
                    onChange={(e) => handleImageProviderChange(e.target.value)}
                  >
                    <option value="">Use Primary Provider ({provider})</option>
                    {providers
                      .filter((item) => (item.known_image_models || []).length > 0)
                      .map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.label}
                        </option>
                      ))}
                  </select>
                  <span className="field-hint">
                    Set this to Google Gemini or OpenAI for working image generation even while NVIDIA NIM is used for chat.
                  </span>
                </div>

                {imgProviderMeta?.editable_base_url && (
                  <div className="form-group">
                    <label htmlFor="image-base-url-input">
                      Image Worker / Endpoint URL
                    </label>
                    <input
                      id="image-base-url-input"
                      type="text"
                      value={imageBaseUrl}
                      onChange={(e) => setImageBaseUrl(e.target.value)}
                      placeholder="https://your-worker.workers.dev/"
                    />
                  </div>
                )}

                {imgProviderMeta?.requires_api_key && (
                  <div className="form-group">
                    <label htmlFor="image-api-key-input">
                      Image Provider API Key (Optional)
                    </label>
                    <input
                      id="image-api-key-input"
                      type="password"
                      value={imageApiKey}
                      onChange={(e) => setImageApiKey(e.target.value)}
                      placeholder={
                        config?.image_has_api_key &&
                        (config?.image_provider || config?.provider) === effectiveImgProvider
                          ? `Saved (${config.image_masked_api_key}) — enter to replace`
                          : `Enter ${imgProviderMeta.label} API key`
                      }
                      autoComplete="off"
                    />
                    <span className="field-hint">
                      {config?.image_has_api_key &&
                      (config?.image_provider || config?.provider) === effectiveImgProvider
                        ? `Active image key: ${config.image_masked_api_key} (leave blank to keep it).`
                        : `No ${imgProviderMeta.label} API key saved yet.`}
                    </span>
                  </div>
                )}

                <div className="form-group">
                  <label htmlFor="image-model-input">Image Model Name</label>
                  {imageModelOptions.length > 0 && (
                    <select
                      aria-label="Select image model"
                      value={imageModelOptions.includes(imageModel) ? imageModel : ""}
                      onChange={(e) => {
                        if (e.target.value) setImageModel(e.target.value);
                      }}
                    >
                      <option value="">
                        Choose from {imageModelOptions.length} supported image models...
                      </option>
                      {imageModelOptions.map((itemId) => (
                        <option key={itemId} value={itemId}>
                          {itemId}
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
                </div>
              </div>
            )}
          </div>

          {/* 3. Multi-Agent Configuration (expandable list + per-agent expandable buttons) */}
          <div className="accordion-card">
            <button
              type="button"
              className="accordion-trigger"
              onClick={() => toggleSection("multi")}
              aria-expanded={openSections.multi}
            >
              <span className="accordion-title">
                {openSections.multi ? "[-]" : "[+]"} Multi-Agent Configuration ({multiAgents.length} Agents)
              </span>
              <span className="accordion-summary">
                Click to configure or add agents
              </span>
            </button>

            {openSections.multi && (
              <div className="accordion-body">
                <div className="label-with-action">
                  <span className="field-hint">
                    Default 3 agents; add as many agents as you want. Click each agent button below to expand its details.
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary btn-small"
                    onClick={handleAddSlot}
                  >
                    + Add More Agent
                  </button>
                </div>

                <div className="agent-slots-list">
                  {multiAgents.map((slot, index) => {
                    const slotMeta = providers.find((p) => p.id === slot.provider);
                    const slotRequiresKey = slotMeta ? slotMeta.requires_api_key : true;
                    const slotEditableUrl = slotMeta ? slotMeta.editable_base_url : false;
                    const modelsForSlot = slotModels[slot.id] || [];
                    const isFetchingSlot = Boolean(slotFetching[slot.id]);
                    const isSlotOpen = Boolean(openSlots[slot.id]);

                    return (
                      <div key={slot.id} className="agent-slot-box">
                        <button
                          type="button"
                          className="slot-toggle-btn"
                          onClick={() => toggleSlot(slot.id)}
                          aria-expanded={isSlotOpen}
                        >
                          <span className="slot-toggle-title">
                            {isSlotOpen ? "[-]" : "[+]"} {slot.name || `Agent ${index + 1}`}
                          </span>
                          <span className="slot-toggle-meta">
                            {slot.provider} / {slot.model || "unset"}
                          </span>
                        </button>

                        {isSlotOpen && (
                          <div className="slot-details">
                            <div className="slot-grid">
                              <div className="form-group">
                                <label htmlFor={`${slot.id}-name`}>Agent Name</label>
                                <input
                                  id={`${slot.id}-name`}
                                  type="text"
                                  value={slot.name}
                                  onChange={(e) =>
                                    updateSlot(index, { name: e.target.value })
                                  }
                                  required
                                />
                              </div>

                              <div className="form-group">
                                <label htmlFor={`${slot.id}-provider`}>Provider</label>
                                <select
                                  id={`${slot.id}-provider`}
                                  value={slot.provider}
                                  onChange={(e) =>
                                    handleSlotProviderChange(index, e.target.value)
                                  }
                                >
                                  {providers
                                    .filter((item) => item.id !== "cloudflare")
                                    .map((item) => (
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
                                  onChange={(e) =>
                                    updateSlot(index, { base_url: e.target.value })
                                  }
                                  placeholder={slotMeta?.default_base_url || "http://..."}
                                />
                              </div>
                            )}

                            {slotRequiresKey && (
                              <div className="form-group">
                                <label htmlFor={`${slot.id}-key`}>
                                  API Key (Optional Override)
                                </label>
                                <input
                                  id={`${slot.id}-key`}
                                  type="password"
                                  value={slot.api_key || ""}
                                  onChange={(e) =>
                                    updateSlot(index, { api_key: e.target.value })
                                  }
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
                                      (item) =>
                                        item.id === slot.model && item.chat_supported
                                    )
                                      ? slot.model
                                      : ""
                                  }
                                  onChange={(e) => {
                                    if (e.target.value)
                                      updateSlot(index, { model: e.target.value });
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
                                onChange={(e) =>
                                  updateSlot(index, { model: e.target.value })
                                }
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

                            {multiAgents.length > 1 && (
                              <div className="slot-actions">
                                <button
                                  type="button"
                                  className="btn btn-secondary btn-small"
                                  onClick={() => handleRemoveSlot(index)}
                                >
                                  Remove Agent
                                </button>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* 4. MCTS & Evaluator Configuration */}
          <div className="accordion-card">
            <button
              type="button"
              className="accordion-trigger"
              onClick={() => toggleSection("mcts")}
              aria-expanded={openSections.mcts}
            >
              <span className="accordion-title">
                {openSections.mcts ? "[-]" : "[+]"} MCTS &amp; Evaluator Settings
              </span>
              <span className="accordion-summary">
                {mctsIterations} iterations, depth {mctsMaxDepth}
              </span>
            </button>

            {openSections.mcts && (
              <div className="accordion-body">
                <div className="slot-grid">
                  <div className="form-group">
                    <label htmlFor="eval-provider">Evaluator Provider</label>
                    <select
                      id="eval-provider"
                      value={evaluatorProvider}
                      onChange={(e) => setEvaluatorProvider(e.target.value)}
                    >
                      <option value="">Use Primary Provider ({provider})</option>
                      {providers.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="form-group">
                    <label htmlFor="eval-model">Evaluator Model (Optional)</label>
                    <input
                      id="eval-model"
                      type="text"
                      value={evaluatorModel}
                      onChange={(e) => setEvaluatorModel(e.target.value)}
                      placeholder={`Default: ${model}`}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="mcts-iterations">MCTS Iterations (1-20)</label>
                    <input
                      id="mcts-iterations"
                      type="number"
                      min={1}
                      max={20}
                      value={mctsIterations}
                      onChange={(e) => setMctsIterations(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="mcts-depth">Max Tree Depth (1-4)</label>
                    <input
                      id="mcts-depth"
                      type="number"
                      min={1}
                      max={4}
                      value={mctsMaxDepth}
                      onChange={(e) => setMctsMaxDepth(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="mcts-c">UCB1 Exploration (C)</label>
                    <input
                      id="mcts-c"
                      type="number"
                      step="0.1"
                      min="0.1"
                      max="5"
                      value={mctsExploration}
                      onChange={(e) => setMctsExploration(e.target.value)}
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="mcts-prune">Prune Threshold (0-0.95)</label>
                    <input
                      id="mcts-prune"
                      type="number"
                      step="0.05"
                      min="0"
                      max="0.95"
                      value={mctsPruneThreshold}
                      onChange={(e) => setMctsPruneThreshold(e.target.value)}
                    />
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="form-actions">
            <button type="submit" className="btn btn-primary" disabled={isSaving}>
              {isSaving ? "Saving..." : "Save Configuration"}
            </button>
          </div>

          {statusMessage && (
            <div className="status-banner status-banner-success">
              <span>{statusMessage}</span>
              <button
                type="button"
                className="error-close-btn"
                onClick={() => setStatusMessage("")}
                aria-label="Close status message"
                title="Close"
              >
                ×
              </button>
            </div>
          )}
          {errorMessage && (
            <div className="status-banner status-banner-error" role="alert">
              <span>{errorMessage}</span>
              <button
                type="button"
                className="error-close-btn"
                onClick={() => setErrorMessage("")}
                aria-label="Close error message"
                title="Close"
              >
                ×
              </button>
            </div>
          )}
        </form>
      </div>
    </section>
  );
}
