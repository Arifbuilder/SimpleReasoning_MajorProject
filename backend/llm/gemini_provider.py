"""Google Gemini REST API provider implementation."""

import httpx
from llm.attachments import (
    decode_base64_bytes,
    is_image_mime,
    is_pdf_mime,
    merge_text_and_files,
)
from llm.base import BaseLLMProvider, LLMProviderError


class GeminiProvider(BaseLLMProvider):
    """Calls Google's Gemini generateContent REST API using httpx."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, api_key: str):
        if not api_key:
            raise LLMProviderError("Gemini API key is missing. Add it in Settings.", status_code=400)
        self.api_key = api_key

    async def generate(
        self,
        messages: list[dict],
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        url = f"{self.BASE_URL}/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        # Gemini expects role "model" instead of "assistant" and supports inline_data parts
        contents = []
        for msg in messages:
            attachments = msg.get("attachments", [])
            parts: list[dict] = []

            combined_text = merge_text_and_files(
                msg.get("content", ""),
                attachments,
                include_pdf_as_text=False,
            )
            if combined_text:
                parts.append({"text": combined_text})

            for att in attachments:
                mime = att["mime_type"]
                name = att["name"]
                if is_image_mime(mime) or is_pdf_mime(mime, name):
                    decode_base64_bytes(att["data"], name)
                    effective_mime = "application/pdf" if is_pdf_mime(mime, name) else mime
                    parts.append(
                        {
                            "inline_data": {
                                "mime_type": effective_mime,
                                "data": att["data"],
                            }
                        }
                    )

            contents.append(
                {
                    "role": "model" if msg["role"] == "assistant" else "user",
                    "parts": parts,
                }
            )

        payload: dict = {"contents": contents}
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise LLMProviderError(f"Network error contacting Gemini API: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            detail = _extract_gemini_error(response)
            raise LLMProviderError(f"Gemini API error ({response.status_code}): {detail}", status_code=response.status_code)

        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise LLMProviderError("Gemini returned no candidates in response.", status_code=502)

        parts = candidates[0].get("content", {}).get("parts", [])
        text_chunks = [part.get("text", "") for part in parts if "text" in part]
        reply = "".join(text_chunks).strip()
        if not reply:
            raise LLMProviderError("Gemini returned an empty response.", status_code=502)
        return reply

    async def generate_image(
        self,
        prompt: str,
        model: str,
    ) -> tuple[str, list[dict]]:
        if not model:
            raise LLMProviderError("Gemini image model name is missing. Set it in Settings.", status_code=400)

        url = f"{self.BASE_URL}/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.RequestError as exc:
            raise LLMProviderError(f"Network error contacting Gemini API: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            detail = _extract_gemini_error(response)
            raise LLMProviderError(f"Gemini API error ({response.status_code}): {detail}", status_code=response.status_code)

        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise LLMProviderError("Gemini returned no candidates in image response.", status_code=502)

        parts = candidates[0].get("content", {}).get("parts", [])
        captions: list[str] = []
        images: list[dict] = []

        for idx, part in enumerate(parts, start=1):
            if part.get("text"):
                captions.append(part["text"].strip())
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                mime_type = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                ext = mime_type.split("/")[-1].replace("jpeg", "jpg")
                images.append(
                    {
                        "name": f"generated-{idx}.{ext}",
                        "mime_type": mime_type,
                        "data": inline["data"],
                    }
                )

        if not images:
            raise LLMProviderError(
                "Gemini did not return an image. Check that your Image Model supports image output.",
                status_code=502,
            )

        caption = "\n".join(captions).strip() or "Generated image:"
        return caption, images

    async def list_models(self) -> list[str]:
        url = f"{self.BASE_URL}?pageSize=100"
        headers = {"x-goog-api-key": self.api_key}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(url, headers=headers)
        except httpx.RequestError as exc:
            raise LLMProviderError(f"Network error listing Gemini models: {exc}", status_code=502) from exc

        if response.status_code >= 400:
            detail = _extract_gemini_error(response)
            raise LLMProviderError(
                f"Gemini API error ({response.status_code}): {detail}",
                status_code=response.status_code,
            )

        data = response.json()
        models: list[str] = []
        for item in data.get("models", []):
            methods = item.get("supportedGenerationMethods", [])
            if "generateContent" in methods and item.get("name"):
                models.append(item["name"].removeprefix("models/"))
        return sorted(set(models))


def _extract_gemini_error(response: httpx.Response) -> str:
    """Extract a concise error message from Gemini's JSON error body."""
    try:
        payload = response.json()
        return payload.get("error", {}).get("message", response.text)
    except ValueError:
        return response.text
