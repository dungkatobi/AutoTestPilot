"""Google Gemini LLM client using the google-genai SDK."""

import asyncio
from typing import Any

from app.services.llm.base import BaseLLMClient, LLMError, parse_json_payload


class GeminiClient(BaseLLMClient):
    """Async wrapper around google-genai Client."""

    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash-lite") -> None:
        if not api_key:
            raise LLMError("Gemini API key is required.")
        self.api_key = api_key
        self.model_name = model_name

    def _call_sync(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        config_kwargs: dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": 0.2,
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        response = client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
        text = getattr(response, "text", None)
        if not text:
            raise LLMError("Gemini returned an empty response.")
        return str(text)

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        try:
            return await asyncio.to_thread(self._call_sync, system_prompt, user_prompt, False)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc

    async def generate_json(self, system_prompt: str, user_prompt: str) -> Any:
        try:
            raw = await asyncio.to_thread(self._call_sync, system_prompt, user_prompt, True)
            return parse_json_payload(raw)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Gemini JSON request failed: {exc}") from exc
