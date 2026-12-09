"""Factory helper that returns the right LLM provider instance."""

from config import SUPPORTED_PROVIDERS, AppConfig
from llm.base import BaseLLMProvider, LLMProviderError
from llm.cloudflare_provider import CloudflareProvider
from llm.gemini_provider import GeminiProvider
from llm.ollama_provider import OllamaProvider
from llm.openai_provider import OpenAIProvider


def get_llm_provider(config: AppConfig) -> BaseLLMProvider:
    """Instantiate the active LLM provider from runtime configuration."""
    provider = config.provider.lower()
    meta = SUPPORTED_PROVIDERS.get(provider)
    if meta is None:
        raise LLMProviderError(f"Unsupported LLM provider: {config.provider}", status_code=400)

    if provider == "gemini":
        return GeminiProvider(api_key=config.api_key)
    if provider == "cloudflare":
        return CloudflareProvider(
            api_key=config.api_key,
            base_url=config.base_url or meta["default_base_url"],
        )
    if provider == "ollama":
        return OllamaProvider(base_url=config.base_url or meta["default_base_url"])

    # OpenAI, Grok (xAI), NVIDIA NIM, Groq, OpenRouter, and Custom share the OpenAI-compatible API
    base_url = config.base_url or meta["default_base_url"]
    return OpenAIProvider(
        api_key=config.api_key,
        base_url=base_url,
        provider_label=meta["label"],
        require_api_key=(provider != "custom"),
    )
