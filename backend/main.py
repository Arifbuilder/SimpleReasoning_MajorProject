"""FastAPI entry point for the Deep Reason backend."""

import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agents import get_agent, list_agents
from config import (
    SUPPORTED_PROVIDERS,
    AgentSlotConfig,
    AppConfig,
    get_config,
    mask_api_key,
    resolve_api_key_for_provider,
    update_config,
)
from llm import LLMProviderError, get_llm_provider
from llm.base import classify_model
from schemas import (
    AgentSlotConfigResponse,
    ChatRequest,
    ChatResponse,
    ConfigResponse,
    ConfigUpdateRequest,
    ModelOption,
    ModelsRequest,
    ModelsResponse,
    MultiAgentReply,
    ProviderOption,
)

app = FastAPI(
    title="Deep Reason API",
    description="Stage 1 Basic Chatbot Foundation for Deep Reason",
    version="0.1.0",
)

# Allow the Vite frontend dev server to call the backend during local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _build_config_response() -> ConfigResponse:
    """Serialize current runtime config without exposing raw API keys."""
    cfg = get_config()
    providers = [
        ProviderOption(
            id=provider_id,
            label=meta["label"],
            default_model=meta["default_model"],
            default_image_model=meta["default_image_model"],
            default_base_url=meta["default_base_url"],
            requires_api_key=meta["requires_api_key"],
            editable_base_url=meta["editable_base_url"],
        )
        for provider_id, meta in SUPPORTED_PROVIDERS.items()
    ]
    multi_agents = []
    for slot in cfg.multi_agents:
        effective_key = resolve_api_key_for_provider(slot.provider, slot.api_key)
        multi_agents.append(
            AgentSlotConfigResponse(
                id=slot.id,
                name=slot.name,
                provider=slot.provider,
                model=slot.model,
                base_url=slot.base_url,
                system_prompt=slot.system_prompt,
                has_api_key=bool(effective_key),
                masked_api_key=mask_api_key(effective_key),
            )
        )

    configured_providers = [p for p, key in cfg.provider_keys.items() if key]

    return ConfigResponse(
        provider=cfg.provider,
        model=cfg.model,
        image_model=cfg.image_model,
        base_url=cfg.base_url,
        agent=cfg.agent,
        has_api_key=bool(cfg.api_key),
        masked_api_key=mask_api_key(cfg.api_key),
        providers=providers,
        agents=list_agents(),
        multi_agents=multi_agents,
        configured_providers=configured_providers,
    )


async def _run_agent_slot(slot: AgentSlotConfig, messages: list[dict]) -> MultiAgentReply:
    """Execute one agent slot independently so all 3 slots can run concurrently."""
    if not slot.model.strip():
        return MultiAgentReply(
            agent_id=slot.id,
            agent_name=slot.name,
            provider=slot.provider,
            model=slot.model,
            error="No model selected for this agent.",
        )

    effective_key = resolve_api_key_for_provider(slot.provider, slot.api_key)
    slot_cfg = AppConfig(
        provider=slot.provider,
        model=slot.model,
        image_model="",
        api_key=effective_key,
        base_url=slot.base_url,
        agent=slot.id,
    )

    try:
        llm_provider = get_llm_provider(slot_cfg)
        reply = await llm_provider.generate(
            messages=messages,
            model=slot.model,
            system_prompt=slot.system_prompt or None,
        )
        return MultiAgentReply(
            agent_id=slot.id,
            agent_name=slot.name,
            provider=slot.provider,
            model=slot.model,
            reply=reply,
        )
    except LLMProviderError as exc:
        return MultiAgentReply(
            agent_id=slot.id,
            agent_name=slot.name,
            provider=slot.provider,
            model=slot.model,
            error=str(exc),
        )
    except Exception as exc:
        return MultiAgentReply(
            agent_id=slot.id,
            agent_name=slot.name,
            provider=slot.provider,
            model=slot.model,
            error=f"Unexpected error: {exc}",
        )


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    """Simple health endpoint to verify the backend server is running."""
    return {"status": "ok"}


@app.get("/api/config", response_model=ConfigResponse)
async def read_config() -> ConfigResponse:
    """Return active provider/model/agent settings and masked API key status."""
    return _build_config_response()


@app.post("/api/config", response_model=ConfigResponse)
async def save_config(request: ConfigUpdateRequest) -> ConfigResponse:
    """Update active provider, model, API key, selected agent, and 3-agent slots."""
    try:
        get_agent(request.agent)
        slot_dicts = (
            [slot.model_dump() for slot in request.multi_agents]
            if request.multi_agents is not None
            else None
        )
        update_config(
            provider=request.provider,
            model=request.model,
            image_model=request.image_model,
            api_key=request.api_key,
            base_url=request.base_url,
            agent=request.agent,
            multi_agents=slot_dicts,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _build_config_response()


@app.post("/api/models", response_model=ModelsResponse)
async def fetch_models(request: ModelsRequest) -> ModelsResponse:
    """List available models for the selected provider using supplied or saved credentials."""
    cfg = get_config()
    provider_id = request.provider.strip().lower()
    meta = SUPPORTED_PROVIDERS.get(provider_id)
    if meta is None:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {request.provider}")

    effective_key = resolve_api_key_for_provider(provider_id, request.api_key or "")
    effective_base_url = (request.base_url or "").strip() or meta["default_base_url"]
    temp_cfg = AppConfig(
        provider=provider_id,
        model=cfg.model,
        image_model=cfg.image_model,
        api_key=effective_key,
        base_url=effective_base_url,
        agent=cfg.agent,
    )

    try:
        llm_provider = get_llm_provider(temp_cfg)
        raw_models = await llm_provider.list_models()
    except LLMProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    classified = [ModelOption(**classify_model(model_id)) for model_id in raw_models]
    # Show working chat models first, followed by disabled non-chat models
    classified.sort(key=lambda item: (not item.chat_supported, item.id.lower()))
    return ModelsResponse(provider=provider_id, models=classified)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Send conversation messages through the active agent, image generator, or 3 parallel agents."""
    for msg in request.messages:
        if not msg.content.strip() and not msg.attachments:
            raise HTTPException(
                status_code=400,
                detail="Each message must include text or at least one attachment.",
            )

    cfg = get_config()
    selected_agent_id = (request.agent or cfg.agent).strip().lower()

    try:
        if request.mode == "multi":
            messages = [msg.model_dump() for msg in request.messages]
            results = await asyncio.gather(
                *[_run_agent_slot(slot, messages) for slot in cfg.multi_agents]
            )
            return ChatResponse(
                reply="",
                attachments=[],
                responses=list(results),
                provider="multi",
                model="3-agents",
                agent="multi",
            )

        agent = get_agent(selected_agent_id)
        llm_provider = get_llm_provider(cfg)

        if request.mode == "image":
            latest_prompt = request.messages[-1].content.strip()
            if not latest_prompt:
                raise HTTPException(
                    status_code=400,
                    detail="Enter a text prompt describing the image you want to generate.",
                )
            reply, generated_images = await agent.run_image(
                prompt=latest_prompt,
                llm_provider=llm_provider,
                image_model=cfg.image_model,
            )
            return ChatResponse(
                reply=reply,
                attachments=generated_images,
                responses=[],
                provider=cfg.provider,
                model=cfg.image_model or cfg.model,
                agent=agent.agent_id,
            )

        messages = [msg.model_dump() for msg in request.messages]
        reply = await agent.run(
            messages=messages,
            llm_provider=llm_provider,
            model=cfg.model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return ChatResponse(
        reply=reply,
        attachments=[],
        responses=[],
        provider=cfg.provider,
        model=cfg.model,
        agent=agent.agent_id,
    )
