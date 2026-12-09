"""Backend runtime configuration for Deep Reason.

Loads initial defaults from environment variables (.env) and keeps active
settings in memory so the UI can update them without exposing raw API keys.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
from dotenv import load_dotenv

# Load backend/.env if present (safe no-op if the user configures via UI instead)
ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)


@dataclass
class AgentSlotConfig:
    id: str
    name: str
    provider: str
    model: str
    base_url: str
    api_key: str
    system_prompt: str


@dataclass
class AppConfig:
    provider: str
    model: str
    image_provider: str
    image_model: str
    image_base_url: str
    api_key: str
    base_url: str
    agent: str
    evaluator_provider: str = ""
    evaluator_model: str = ""
    mcts_iterations: int = 4
    mcts_exploration: float = 1.41
    mcts_max_depth: int = 2
    mcts_prune_threshold: float = 0.40
    provider_keys: dict[str, str] = field(default_factory=dict)
    multi_agents: list[AgentSlotConfig] = field(default_factory=list)


# Supported providers and sensible default models/URLs for the UI dropdown
SUPPORTED_PROVIDERS = {
    "gemini": {
        "label": "Google Gemini",
        "default_model": "gemini-3.5-flash-lite",
        "default_image_model": "gemini-3.1-flash-image-preview",
        "known_image_models": [
            "gemini-3.1-flash-image-preview",
            "gemini-2.5-flash-image",
        ],
        "default_base_url": "",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "openai": {
        "label": "OpenAI",
        "default_model": "gpt-4o-mini",
        "default_image_model": "gpt-image-1",
        "known_image_models": ["gpt-image-1", "dall-e-3"],
        "default_base_url": "https://api.openai.com/v1",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "grok": {
        "label": "Grok (xAI)",
        "default_model": "grok-3-mini",
        "default_image_model": "grok-2-image",
        "known_image_models": ["grok-2-image"],
        "default_base_url": "https://api.x.ai/v1",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "nvidia": {
        "label": "NVIDIA NIM",
        "default_model": "minimaxai/minimax-m3.1-flash",
        "default_image_model": "black-forest-labs/flux.1-schnell",
        "known_image_models": [
            "black-forest-labs/flux.1-schnell",
            "black-forest-labs/flux.1-dev",
            "stabilityai/stable-diffusion-3-medium",
        ],
        "default_base_url": "https://integrate.api.nvidia.com/v1",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "groq": {
        "label": "Groq",
        "default_model": "llama-3.3-70b-versatile",
        "default_image_model": "",
        "known_image_models": [],
        "default_base_url": "https://api.groq.com/openai/v1",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "openrouter": {
        "label": "OpenRouter",
        "default_model": "openai/gpt-4o-mini",
        "default_image_model": "",
        "known_image_models": [],
        "default_base_url": "https://openrouter.ai/api/v1",
        "requires_api_key": True,
        "editable_base_url": False,
    },
    "custom": {
        "label": "Custom (OpenAI-Compatible)",
        "default_model": "",
        "default_image_model": "",
        "known_image_models": [],
        "default_base_url": "http://localhost:1234/v1",
        "requires_api_key": True,
        "editable_base_url": True,
    },
    "cloudflare": {
        "label": "Cloudflare Workers AI (Image)",
        "default_model": "@cf/black-forest-labs/flux-1-schnell",
        "default_image_model": "@cf/black-forest-labs/flux-1-schnell",
        "known_image_models": ["@cf/black-forest-labs/flux-1-schnell"],
        "default_base_url": "",
        "requires_api_key": True,
        "editable_base_url": True,
    },
    "ollama": {
        "label": "Ollama (Local)",
        "default_model": "llama3.2",
        "default_image_model": "",
        "known_image_models": [],
        "default_base_url": "http://localhost:11434",
        "requires_api_key": False,
        "editable_base_url": True,
    },
}

_initial_provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
_initial_meta = SUPPORTED_PROVIDERS.get(_initial_provider, SUPPORTED_PROVIDERS["gemini"])
_initial_key = os.getenv("LLM_API_KEY", "").strip()
_initial_model = os.getenv("LLM_MODEL", _initial_meta["default_model"]).strip()
_initial_base_url = os.getenv(
    "LLM_BASE_URL",
    os.getenv("OLLAMA_BASE_URL", _initial_meta["default_base_url"]),
).strip()
_initial_cf_key = os.getenv("CLOUDFLARE_API_KEY", "").strip()
_initial_cf_url = os.getenv("CLOUDFLARE_WORKER_URL", "").strip()

_initial_provider_keys: dict[str, str] = {}
if _initial_key:
    _initial_provider_keys[_initial_provider] = _initial_key
if _initial_cf_key:
    _initial_provider_keys["cloudflare"] = _initial_cf_key


def _default_multi_agents(provider: str, model: str, base_url: str) -> list[AgentSlotConfig]:
    """Create 3 default agent slots with distinct reasoning perspectives."""
    slot_1_model = os.getenv("AGENT_1_MODEL", "").strip() or model
    slot_2_model = os.getenv("AGENT_2_MODEL", "").strip() or model
    slot_3_model = os.getenv("AGENT_3_MODEL", "").strip() or model
    return [
        AgentSlotConfig(
            id="agent_1",
            name="Agent 1 (Direct)",
            provider=provider,
            model=slot_1_model,
            base_url=base_url,
            api_key="",
            system_prompt=(
                "You are Agent 1 (Direct). Give a clear, concise, and practical answer."
            ),
        ),
        AgentSlotConfig(
            id="agent_2",
            name="Agent 2 (Analytical)",
            provider=provider,
            model=slot_2_model,
            base_url=base_url,
            api_key="",
            system_prompt=(
                "You are Agent 2 (Analytical). Break down the reasoning step-by-step, "
                "check assumptions, and point out edge cases or tradeoffs."
            ),
        ),
        AgentSlotConfig(
            id="agent_3",
            name="Agent 3 (Creative)",
            provider=provider,
            model=slot_3_model,
            base_url=base_url,
            api_key="",
            system_prompt=(
                "You are Agent 3 (Creative). Offer an alternative perspective, "
                "unconventional ideas, or a different way to frame the problem."
            ),
        ),
    ]


# Single in-memory runtime config for Stage 1
_runtime_config = AppConfig(
    provider=_initial_provider,
    model=_initial_model,
    image_provider=os.getenv("LLM_IMAGE_PROVIDER", "").strip().lower(),
    image_model=os.getenv("LLM_IMAGE_MODEL", _initial_meta["default_image_model"]).strip(),
    image_base_url=os.getenv("LLM_IMAGE_BASE_URL", _initial_cf_url).strip(),
    api_key=_initial_key,
    base_url=_initial_base_url,
    agent=os.getenv("ACTIVE_AGENT", "chatbot").strip().lower(),
    provider_keys=_initial_provider_keys,
    multi_agents=_default_multi_agents(_initial_provider, _initial_model, _initial_base_url),
)


def get_config() -> AppConfig:
    """Return the active runtime configuration."""
    return _runtime_config


def mask_api_key(api_key: str) -> str:
    """Return a masked preview of an API key so raw secrets never leave the backend."""
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return f"{api_key[:4]}...{api_key[-4:]}"


def resolve_api_key_for_provider(provider: str, override_key: str = "") -> str:
    """Return an explicit override key if provided, otherwise the saved key for that provider."""
    if override_key and override_key.strip():
        return override_key.strip()
    normalized = provider.strip().lower()
    if normalized in _runtime_config.provider_keys:
        return _runtime_config.provider_keys[normalized]
    if normalized == _runtime_config.provider:
        return _runtime_config.api_key
    return ""


def update_config(
    provider: str | None = None,
    model: str | None = None,
    image_provider: str | None = None,
    image_model: str | None = None,
    image_base_url: str | None = None,
    api_key: str | None = None,
    image_api_key: str | None = None,
    base_url: str | None = None,
    agent: str | None = None,
    evaluator_provider: str | None = None,
    evaluator_model: str | None = None,
    mcts_iterations: int | None = None,
    mcts_exploration: float | None = None,
    mcts_max_depth: int | None = None,
    mcts_prune_threshold: float | None = None,
    multi_agents: list[dict] | None = None,
) -> AppConfig:
    """Update active runtime configuration from validated user settings."""
    if provider is not None:
        normalized = provider.strip().lower()
        if normalized not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported provider: {provider}")
        if normalized != _runtime_config.provider:
            if base_url is None:
                _runtime_config.base_url = SUPPORTED_PROVIDERS[normalized]["default_base_url"]
            # Restore saved key for this provider if no new key was submitted
            if not (api_key and api_key.strip()):
                _runtime_config.api_key = _runtime_config.provider_keys.get(normalized, "")
        _runtime_config.provider = normalized

    if model is not None and model.strip():
        _runtime_config.model = model.strip()

    if image_provider is not None:
        img_prov = image_provider.strip().lower()
        if img_prov and img_prov not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported image provider: {image_provider}")
        _runtime_config.image_provider = img_prov

    if image_model is not None:
        _runtime_config.image_model = image_model.strip()

    if image_base_url is not None:
        _runtime_config.image_base_url = image_base_url.strip()

    # Only replace the stored key when a non-empty key is submitted
    if api_key is not None and api_key.strip():
        cleaned_key = api_key.strip()
        _runtime_config.api_key = cleaned_key
        _runtime_config.provider_keys[_runtime_config.provider] = cleaned_key

    if image_api_key is not None and image_api_key.strip():
        target_img_prov = _runtime_config.image_provider or _runtime_config.provider
        _runtime_config.provider_keys[target_img_prov] = image_api_key.strip()

    if base_url is not None and base_url.strip():
        _runtime_config.base_url = base_url.strip().rstrip("/")

    if agent is not None and agent.strip():
        _runtime_config.agent = agent.strip().lower()

    if evaluator_provider is not None:
        ev_prov = evaluator_provider.strip().lower()
        if ev_prov and ev_prov not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported evaluator provider: {evaluator_provider}")
        _runtime_config.evaluator_provider = ev_prov

    if evaluator_model is not None:
        _runtime_config.evaluator_model = evaluator_model.strip()

    if mcts_iterations is not None:
        _runtime_config.mcts_iterations = max(1, min(20, int(mcts_iterations)))

    if mcts_exploration is not None:
        _runtime_config.mcts_exploration = max(0.1, min(5.0, float(mcts_exploration)))

    if mcts_max_depth is not None:
        _runtime_config.mcts_max_depth = max(1, min(4, int(mcts_max_depth)))

    if mcts_prune_threshold is not None:
        _runtime_config.mcts_prune_threshold = max(0.0, min(0.95, float(mcts_prune_threshold)))

    if multi_agents is not None:
        existing_by_id = {slot.id: slot for slot in _runtime_config.multi_agents}
        updated_slots: list[AgentSlotConfig] = []
        for idx, raw_slot in enumerate(multi_agents, start=1):
            slot_id = (raw_slot.get("id") or f"agent_{idx}").strip()
            slot_provider = (raw_slot.get("provider") or _runtime_config.provider).strip().lower()
            if slot_provider not in SUPPORTED_PROVIDERS:
                raise ValueError(f"Unsupported provider for {slot_id}: {slot_provider}")

            meta = SUPPORTED_PROVIDERS[slot_provider]
            prev = existing_by_id.get(slot_id)

            raw_key = (raw_slot.get("api_key") or "").strip()
            if raw_key:
                slot_key = raw_key
                _runtime_config.provider_keys[slot_provider] = raw_key
            elif prev and prev.provider == slot_provider:
                slot_key = prev.api_key
            else:
                slot_key = ""

            slot_base_url = (raw_slot.get("base_url") or "").strip() or meta["default_base_url"]
            slot_model = (raw_slot.get("model") or "").strip() or meta["default_model"]
            slot_name = (raw_slot.get("name") or f"Agent {idx}").strip()
            slot_prompt = (raw_slot.get("system_prompt") or "").strip()

            updated_slots.append(
                AgentSlotConfig(
                    id=slot_id,
                    name=slot_name,
                    provider=slot_provider,
                    model=slot_model,
                    base_url=slot_base_url.rstrip("/"),
                    api_key=slot_key,
                    system_prompt=slot_prompt,
                )
            )
        if updated_slots:
            _runtime_config.multi_agents = updated_slots

    return _runtime_config
