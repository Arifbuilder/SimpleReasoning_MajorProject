"""Pydantic request and response models for the Deep Reason API."""

from typing import Literal
from pydantic import BaseModel, Field


class Attachment(BaseModel):
    name: str = Field(..., min_length=1)
    mime_type: str = Field(..., min_length=1)
    data: str = Field(..., min_length=1)  # Base64-encoded file bytes


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = ""
    attachments: list[Attachment] = Field(default_factory=list)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1)
    agent: str | None = None
    mode: Literal["chat", "image", "multi"] = "chat"


class MultiAgentReply(BaseModel):
    agent_id: str
    agent_name: str
    provider: str
    model: str
    reply: str = ""
    error: str = ""


class ChatResponse(BaseModel):
    reply: str = ""
    attachments: list[Attachment] = Field(default_factory=list)
    responses: list[MultiAgentReply] = Field(default_factory=list)
    provider: str
    model: str
    agent: str


class AgentSlotConfigRequest(BaseModel):
    id: str
    name: str = Field(..., min_length=1)
    provider: str
    model: str = ""
    base_url: str | None = None
    api_key: str | None = None
    system_prompt: str = ""


class AgentSlotConfigResponse(BaseModel):
    id: str
    name: str
    provider: str
    model: str
    base_url: str
    system_prompt: str
    has_api_key: bool
    masked_api_key: str


class ConfigUpdateRequest(BaseModel):
    provider: str
    model: str = Field(..., min_length=1)
    image_model: str | None = None
    api_key: str | None = None
    base_url: str | None = None
    agent: str = "chatbot"
    multi_agents: list[AgentSlotConfigRequest] | None = None


class ProviderOption(BaseModel):
    id: str
    label: str
    default_model: str
    default_image_model: str
    default_base_url: str
    requires_api_key: bool
    editable_base_url: bool


class AgentOption(BaseModel):
    id: str
    name: str
    description: str
    enabled: bool


class ConfigResponse(BaseModel):
    provider: str
    model: str
    image_model: str
    base_url: str
    agent: str
    has_api_key: bool
    masked_api_key: str
    providers: list[ProviderOption]
    agents: list[AgentOption]
    multi_agents: list[AgentSlotConfigResponse]
    configured_providers: list[str]


class ModelsRequest(BaseModel):
    provider: str
    api_key: str | None = None
    base_url: str | None = None


class ModelOption(BaseModel):
    id: str
    label: str
    chat_supported: bool = True
    image_supported: bool = False
    reason: str = ""


class ModelsResponse(BaseModel):
    provider: str
    models: list[ModelOption]
