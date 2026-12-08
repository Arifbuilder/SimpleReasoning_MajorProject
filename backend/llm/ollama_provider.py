"""Local Ollama REST API provider implementation."""

import httpx
from llm.attachments import decode_base64_bytes, is_image_mime, merge_text_and_files
from llm.base import BaseLLMProvider, LLMProviderError


class OllamaProvider(BaseLLMProvider):
    """Calls a local Ollama server's /api/chat endpoint (no API key needed)."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip("/")

    async def generate(
        self,
        messages: list[dict],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        url = f"{self.base_url}/api/chat"

        formatted_messages: list[dict] = []
        if system_prompt:
            formatted_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            attachments = msg.get("attachments", [])
            combined_text = merge_text_and_files(
                msg.get("content", ""),
                attachments,
                include_pdf_as_text=True,
            )
            images = []
            for att in attachments:
                if is_image_mime(att["mime_type"]):
                    decode_base64_bytes(att["data"], att["name"])
                    images.append(att["data"])

            entry: dict = {"role": msg["role"], "content": combined_text}
            if images:
                entry["images"] = images
            formatted_messages.append(entry)

        payload = {
            "model": model,
            "messages": formatted_messages,
            "stream": False,
        }

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(url, json=payload)
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Could not reach local Ollama server at {self.base_url}. Is Ollama running? ({exc})",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise LLMProviderError(
                f"Ollama error ({response.status_code}): {response.text}",
                status_code=response.status_code,
            )

        data = response.json()
        reply = data.get("message", {}).get("content", "").strip()
        if not reply:
            raise LLMProviderError("Ollama returned an empty response.", status_code=502)
        return reply

    async def list_models(self) -> list[str]:
        url = f"{self.base_url}/api/tags"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url)
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Could not reach local Ollama server at {self.base_url}. Is Ollama running? ({exc})",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise LLMProviderError(
                f"Ollama error ({response.status_code}): {response.text}",
                status_code=response.status_code,
            )

        data = response.json()
        models = [item["name"] for item in data.get("models", []) if item.get("name")]
        return sorted(set(models))
