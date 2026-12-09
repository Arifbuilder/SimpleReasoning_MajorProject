"""OpenAI-compatible Chat Completions REST API provider implementation.

Supports OpenAI, xAI Grok, NVIDIA NIM, Groq, OpenRouter, and any custom
OpenAI-compatible endpoint by swapping `base_url`.
"""

import base64
import httpx
from llm.attachments import decode_base64_bytes, is_image_mime, merge_text_and_files
from llm.base import BaseLLMProvider, LLMProviderError


class OpenAIProvider(BaseLLMProvider):
    """Calls OpenAI-compatible /chat/completions, /images/generations, and /models endpoints."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        provider_label: str = "OpenAI",
        require_api_key: bool = True,
    ):
        if require_api_key and not api_key:
            raise LLMProviderError(
                f"{provider_label} API key is missing. Add it in Settings.",
                status_code=400,
            )
        self.api_key = api_key
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.provider_label = provider_label

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def generate(
        self,
        messages: list[dict],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        url = f"{self.base_url}/chat/completions"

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
            image_atts = [att for att in attachments if is_image_mime(att["mime_type"])]

            if image_atts:
                content_parts: list[dict] = []
                if combined_text:
                    content_parts.append({"type": "text", "text": combined_text})
                for att in image_atts:
                    decode_base64_bytes(att["data"], att["name"])
                    content_parts.append(
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{att['mime_type']};base64,{att['data']}"
                            },
                        }
                    )
                formatted_messages.append({"role": msg["role"], "content": content_parts})
            else:
                formatted_messages.append({"role": msg["role"], "content": combined_text})

        payload = {
            "model": model,
            "messages": formatted_messages,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, headers=self._headers(), json=payload)
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error contacting {self.provider_label} API: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            detail = _extract_openai_error(response)
            raise LLMProviderError(
                f"{self.provider_label} API error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )

        data = response.json()
        choices = data.get("choices", [])
        if not choices:
            raise LLMProviderError(
                f"{self.provider_label} returned no choices in response.",
                status_code=502,
            )

        reply = (choices[0].get("message", {}).get("content") or "").strip()
        if not reply:
            raise LLMProviderError(
                f"{self.provider_label} returned an empty response.",
                status_code=502,
            )
        return reply

    async def generate_image(
        self,
        prompt: str,
        model: str,
    ) -> tuple[str, list[dict]]:
        if not model:
            raise LLMProviderError(
                f"{self.provider_label} image model name is missing. Set it in Settings.",
                status_code=400,
            )

        if self.provider_label == "NVIDIA NIM" or "api.nvidia.com" in self.base_url:
            return await self._generate_nvidia_image(prompt=prompt, model=model)

        url = f"{self.base_url}/images/generations"
        payload: dict = {
            "model": model,
            "prompt": prompt,
            "n": 1,
        }
        if self.base_url == "https://api.openai.com/v1":
            payload["size"] = "1024x1024"
        if model.startswith("dall-e"):
            payload["response_format"] = "b64_json"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(url, headers=self._headers(), json=payload)
                if response.status_code >= 400:
                    detail = _extract_openai_error(response)
                    raise LLMProviderError(
                        f"{self.provider_label} Image API error ({response.status_code}): {detail}",
                        status_code=response.status_code,
                    )
                data = response.json()
                items = data.get("data", [])
                if not items:
                    raise LLMProviderError(
                        f"{self.provider_label} returned no image data.",
                        status_code=502,
                    )

                b64_data = items[0].get("b64_json")
                if not b64_data and items[0].get("url"):
                    img_resp = await client.get(items[0]["url"])
                    img_resp.raise_for_status()
                    b64_data = base64.b64encode(img_resp.content).decode("ascii")
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error contacting {self.provider_label} Image API: {exc}",
                status_code=502,
            ) from exc

        if not b64_data:
            raise LLMProviderError(
                f"{self.provider_label} returned an empty image payload.",
                status_code=502,
            )

        return "Generated image:", [
            {
                "name": "generated-1.png",
                "mime_type": "image/png",
                "data": b64_data,
            }
        ]

    async def _generate_nvidia_image(
        self,
        prompt: str,
        model: str,
    ) -> tuple[str, list[dict]]:
        """Call NVIDIA NIM's /v1/genai/{model} endpoint and parse artifacts[].base64."""
        clean_model = model.strip().lstrip("/")
        url = f"https://ai.api.nvidia.com/v1/genai/{clean_model}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        payload: dict = {
            "prompt": prompt,
            "width": 1024,
            "height": 1024,
            "steps": 4 if "schnell" in clean_model.lower() else 30,
        }
        if "flux" in clean_model.lower():
            payload["mode"] = "base"
            payload["cfg_scale"] = 3.5

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error contacting NVIDIA GenAI Image API: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            detail = _extract_openai_error(response)
            raise LLMProviderError(
                f"NVIDIA Image API error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )

        data = response.json()
        artifacts = data.get("artifacts") or []
        b64_data = ""
        if artifacts and isinstance(artifacts[0], dict):
            b64_data = artifacts[0].get("base64", "")
        elif data.get("image"):
            b64_data = data["image"]

        if not b64_data:
            raise LLMProviderError("NVIDIA Image API returned no image data.", status_code=502)

        is_png = b64_data.startswith("iVBOR")
        mime_type = "image/png" if is_png else "image/jpeg"
        ext = "png" if is_png else "jpg"
        return "Generated image:", [
            {
                "name": f"generated-1.{ext}",
                "mime_type": mime_type,
                "data": b64_data,
            }
        ]

    async def list_models(self) -> list[str]:
        url = f"{self.base_url}/models"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error listing {self.provider_label} models: {exc}",
                status_code=502,
            ) from exc

        if response.status_code >= 400:
            detail = _extract_openai_error(response)
            raise LLMProviderError(
                f"{self.provider_label} API error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )

        data = response.json()
        models = [item["id"] for item in data.get("data", []) if item.get("id")]
        return sorted(set(models))


def _extract_openai_error(response: httpx.Response) -> str:
    """Extract a concise error message from an OpenAI-compatible JSON error body."""
    try:
        payload = response.json()
        err = payload.get("error")
        if isinstance(err, dict):
            return err.get("message", response.text)
        return payload.get("message", response.text)
    except ValueError:
        return response.text
