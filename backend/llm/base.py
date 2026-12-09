"""Base interface for all LLM providers.

Every provider (Gemini, OpenAI, Ollama, etc.) implements the same `generate`
method so agents and future MCTS components stay independent of any single vendor.
"""

from abc import ABC, abstractmethod


class LLMProviderError(Exception):
    """Raised when an upstream LLM API request fails or returns invalid data."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class BaseLLMProvider(ABC):
    """Abstract base class defining the contract for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        """Send conversation messages to the LLM and return the assistant's text reply."""
        raise NotImplementedError

    async def generate_image(
        self,
        prompt: str,
        model: str,
    ) -> tuple[str, list[dict]]:
        """Generate an image from a text prompt, returning (caption_text, image_attachments)."""
        raise LLMProviderError(
            "The selected provider does not support image generation.",
            status_code=400,
        )

    async def list_models(self) -> list[str]:
        """Fetch available model IDs from this provider."""
        raise LLMProviderError(
            "Listing models is not supported for this provider.",
            status_code=400,
        )


def classify_model(model_id: str) -> dict:
    """Classify whether a fetched model ID supports text chat or image generation."""
    lower = model_id.lower()

    if any(token in lower for token in ("orpheus", "-tts", "tts-", "tts")):
        return {
            "id": model_id,
            "label": f"{model_id} (Text-to-Speech — not for chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Text-to-Speech model",
        }
    if any(token in lower for token in ("whisper", "transcribe", "stt")):
        return {
            "id": model_id,
            "label": f"{model_id} (Speech-to-Text — not for chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Speech-to-Text model",
        }
    if any(token in lower for token in ("embedding", "embed-", "-embed", "nvclip")):
        return {
            "id": model_id,
            "label": f"{model_id} (Embedding — not for chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Embedding model",
        }
    if any(token in lower for token in ("guard", "moderation", "safeguard", "detector", "gliner", "pii")):
        return {
            "id": model_id,
            "label": f"{model_id} (Safety/Moderation — not for chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Safety/Moderation model",
        }
    if any(token in lower for token in ("sora", "veo")):
        return {
            "id": model_id,
            "label": f"{model_id} (Video — not for chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Video model",
        }
    if any(
        token in lower
        for token in ("dall-e", "gpt-image", "imagen", "flux", "stable-diffusion", "-image", "image-")
    ):
        return {
            "id": model_id,
            "label": f"{model_id} (Image generation model)",
            "chat_supported": False,
            "image_supported": True,
            "reason": "Image generation model",
        }
    if "realtime" in lower or "audio" in lower:
        return {
            "id": model_id,
            "label": f"{model_id} (Realtime/Audio — not for text chat)",
            "chat_supported": False,
            "image_supported": False,
            "reason": "Realtime/Audio model",
        }

    return {
        "id": model_id,
        "label": model_id,
        "chat_supported": True,
        "image_supported": False,
        "reason": "",
    }
