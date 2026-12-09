"""FastAPI entry point for the Deep Reason backend."""

import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agents import EvaluatorAgent, GeneratorAgent, get_agent, list_agents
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
from mcts import MCTSConfig, MCTSEngine, MCTSNode
from schemas import (
    AgentSlotConfigResponse,
    ChatRequest,
    ChatResponse,
    ConfigResponse,
    ConfigUpdateRequest,
    MCTSNodeTrace,
    MCTSRequest,
    MCTSResponse,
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
            known_image_models=meta.get("known_image_models", []),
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

    effective_img_provider = cfg.image_provider or cfg.provider
    effective_img_key = resolve_api_key_for_provider(effective_img_provider)

    return ConfigResponse(
        provider=cfg.provider,
        model=cfg.model,
        image_provider=cfg.image_provider,
        image_model=cfg.image_model,
        image_base_url=cfg.image_base_url,
        image_has_api_key=bool(effective_img_key),
        image_masked_api_key=mask_api_key(effective_img_key),
        base_url=cfg.base_url,
        agent=cfg.agent,
        evaluator_provider=cfg.evaluator_provider,
        evaluator_model=cfg.evaluator_model,
        mcts_iterations=cfg.mcts_iterations,
        mcts_exploration=cfg.mcts_exploration,
        mcts_max_depth=cfg.mcts_max_depth,
        mcts_prune_threshold=cfg.mcts_prune_threshold,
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
        image_provider="",
        image_model="",
        image_base_url="",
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
            image_provider=request.image_provider,
            image_model=request.image_model,
            image_base_url=request.image_base_url,
            api_key=request.api_key,
            image_api_key=request.image_api_key,
            base_url=request.base_url,
            agent=request.agent,
            evaluator_provider=request.evaluator_provider,
            evaluator_model=request.evaluator_model,
            mcts_iterations=request.mcts_iterations,
            mcts_exploration=request.mcts_exploration,
            mcts_max_depth=request.mcts_max_depth,
            mcts_prune_threshold=request.mcts_prune_threshold,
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
        image_provider="",
        image_model=cfg.image_model,
        image_base_url="",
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
            img_provider_id = cfg.image_provider or cfg.provider
            img_meta = SUPPORTED_PROVIDERS.get(img_provider_id, SUPPORTED_PROVIDERS[cfg.provider])
            img_base_url = (
                cfg.image_base_url
                if img_provider_id == "cloudflare"
                else (img_meta["default_base_url"] if img_provider_id != cfg.provider else cfg.base_url)
            )
            img_cfg = AppConfig(
                provider=img_provider_id,
                model=cfg.model,
                image_provider=img_provider_id,
                image_model=cfg.image_model,
                image_base_url=cfg.image_base_url,
                api_key=resolve_api_key_for_provider(img_provider_id),
                base_url=img_base_url,
                agent=agent.agent_id,
            )
            img_llm = get_llm_provider(img_cfg)
            reply, generated_images = await agent.run_image(
                prompt=latest_prompt,
                llm_provider=img_llm,
                image_model=cfg.image_model,
            )
            return ChatResponse(
                reply=reply,
                attachments=generated_images,
                responses=[],
                provider=img_provider_id,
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


@app.post("/api/mcts", response_model=MCTSResponse)
async def run_mcts_best_solution(request: MCTSRequest) -> MCTSResponse:
    """Run Monte Carlo Tree Search across N agent outputs to find the best solution."""
    cfg = get_config()
    messages = [msg.model_dump() for msg in request.messages]
    source_prompt = ""
    for msg in reversed(request.messages):
        if msg.role == "user" and msg.content.strip():
            source_prompt = msg.content.strip()
            break
    if not source_prompt:
        source_prompt = request.messages[-1].content.strip() or "Evaluate attached input"

    # 1. Obtain initial N candidate outputs (reuse existing 3-agent outputs if passed)
    if request.candidates:
        candidate_dicts = [c.model_dump() for c in request.candidates]
    else:
        slot_results = await asyncio.gather(
            *[_run_agent_slot(slot, messages) for slot in cfg.multi_agents]
        )
        candidate_dicts = [r.model_dump() for r in slot_results]

    valid_candidates = [c for c in candidate_dicts if (c.get("reply") or "").strip()]
    if not valid_candidates:
        errors = "; ".join(
            f"{c['agent_name']}: {c['error']}" for c in candidate_dicts if c.get("error")
        )
        raise HTTPException(
            status_code=400,
            detail=errors or "No valid candidate outputs available for MCTS.",
        )

    # 2. Configure Evaluator LLM (defaults to primary provider/model if unset)
    eval_provider_id = cfg.evaluator_provider or cfg.provider
    eval_meta = SUPPORTED_PROVIDERS.get(eval_provider_id, SUPPORTED_PROVIDERS[cfg.provider])
    eval_model = cfg.evaluator_model or cfg.model
    eval_key = resolve_api_key_for_provider(eval_provider_id)
    eval_cfg = AppConfig(
        provider=eval_provider_id,
        model=eval_model,
        image_provider="",
        image_model="",
        image_base_url="",
        api_key=eval_key,
        base_url=eval_meta["default_base_url"] if eval_provider_id != cfg.provider else cfg.base_url,
        agent="evaluator",
    )

    try:
        eval_llm = get_llm_provider(eval_cfg)
    except LLMProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    evaluator = EvaluatorAgent()
    generator = GeneratorAgent()
    slots_by_id = {slot.id: slot for slot in cfg.multi_agents}

    async def evaluate_node(node: MCTSNode) -> tuple[float, str]:
        try:
            return await evaluator.evaluate(
                prompt=source_prompt,
                candidate_content=node.content,
                llm_provider=eval_llm,
                model=eval_model,
            )
        except LLMProviderError as exc:
            return 0.5, f"Evaluator fallback ({exc})"

    async def refine_node(node: MCTSNode) -> dict:
        slot = slots_by_id.get(node.agent_id)
        target_provider_id = slot.provider if slot else cfg.provider
        target_model = slot.model if slot else cfg.model
        target_base_url = slot.base_url if slot else cfg.base_url
        target_key = resolve_api_key_for_provider(
            target_provider_id, slot.api_key if slot else ""
        )
        target_prompt = slot.system_prompt if slot else ""
        target_name = slot.name if slot else (node.agent_name or "Generator")

        try:
            gen_llm = get_llm_provider(
                AppConfig(
                    provider=target_provider_id,
                    model=target_model,
                    image_provider="",
                    image_model="",
                    image_base_url="",
                    api_key=target_key,
                    base_url=target_base_url,
                    agent="generator",
                )
            )
            refined_text = await generator.refine(
                prompt=source_prompt,
                candidate_content=node.content,
                critique=node.critique or "Improve clarity, accuracy, and completeness.",
                llm_provider=gen_llm,
                model=target_model,
                slot_system_prompt=target_prompt,
            )
            return {
                "agent_id": node.agent_id,
                "agent_name": target_name,
                "provider": target_provider_id,
                "model": target_model,
                "reply": refined_text,
            }
        except LLMProviderError:
            return {
                "agent_id": node.agent_id,
                "agent_name": target_name,
                "provider": target_provider_id,
                "model": target_model,
                "reply": node.content,
            }

    engine = MCTSEngine(
        MCTSConfig(
            iterations=cfg.mcts_iterations,
            exploration_constant=cfg.mcts_exploration,
            max_depth=cfg.mcts_max_depth,
            prune_threshold=cfg.mcts_prune_threshold,
        )
    )
    result = await engine.search(
        prompt=source_prompt,
        initial_candidates=valid_candidates,
        refine_fn=refine_node,
        evaluate_fn=evaluate_node,
    )

    best = result.best_node
    return MCTSResponse(
        best_solution=best.content,
        winning_agent_name=best.agent_name,
        winning_provider=best.provider,
        winning_model=best.model,
        winning_score=round(best.average_value, 3),
        critique=best.critique,
        iterations_run=result.iterations_run,
        nodes_explored=len(result.all_nodes),
        pruned_count=result.pruned_count,
        winning_path=result.winning_path,
        trace=[MCTSNodeTrace(**node.to_summary_dict()) for node in result.all_nodes],
        source_prompt=source_prompt,
    )
