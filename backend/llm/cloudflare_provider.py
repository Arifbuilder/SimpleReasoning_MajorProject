"""Cloudflare Workers AI image-generation provider implementation."""

import httpx
from llm.base import BaseLLMProvider, LLMProviderError


class CloudflareProvider(BaseLLMProvider):
    """Calls a deployed Cloudflare Worker endpoint with POST {"prompt": "..."}."""

    def __init__(self, api_key: str, base_url: str):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "").strip()

    async def generate(
        self,
        messages: list[dict],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        raise LLMProviderError(
            "Cloudflare Workers AI endpoint is configured for image generation. Switch to the Image tab.",
            status_code=400,
        )

    async def generate_image(
        self,
        prompt: str,
        model: str,
    ) -> tuple[str, list[dict]]:
        if not self.base_url:
            raise LLMProviderError(
                "Cloudflare Worker endpoint URL is missing. Set it in Settings -> Image Generation.",
                status_code=400,
            )

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    self.base_url,
                    headers=headers,
                    json={"prompt": prompt},
                )
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error contacting Cloudflare Worker: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            raise LLMProviderError(
                f"Cloudflare Worker error ({response.status_code}): {response.text}",
                status_code=response.status_code,
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMProviderError(
                "Cloudflare Worker returned non-JSON response.",
                status_code=502,
            ) from exc

        if data.get("success") is False:
            raise LLMProviderError(
                f"Cloudflare Worker failed: {data.get('error') or response.text}",
                status_code=502,
            )

        raw_image = (data.get("image") or "").strip()
        if not raw_image:
            raise LLMProviderError(
                "Cloudflare Worker response did not include an 'image' field.",
                status_code=502,
            )

        mime_type = "image/jpeg"
        b64_data = raw_image
        if raw_image.startswith("data:") and ";base64," in raw_image:
            header, b64_data = raw_image.split(";base64,", 1)
            mime_type = header.removeprefix("data:") or "image/jpeg"
        elif raw_image.startswith("iVBOR"):
            mime_type = "image/png"

        ext = mime_type.split("/")[-1].replace("jpeg", "jpg")
        model_label = data.get("model") or model or "FLUX.1 Schnell"

        return f"Generated image ({model_label}):", [
            {
                "name": f"generated-1.{ext}",
                "mime_type": mime_type,
                "data": b64_data,
            }
        ]
