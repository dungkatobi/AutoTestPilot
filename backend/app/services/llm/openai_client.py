"""OpenAI and OpenAI-compatible custom base_url LLM client."""

from typing import Any, Optional

from app.services.llm.base import BaseLLMClient, LLMError, parse_json_payload


class OpenAIClient(BaseLLMClient):
    """Async client supporting OpenAI and custom OpenAI-compatible endpoints."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
    ) -> None:
        if not api_key:
            raise LLMError("OpenAI/Custom API key is required.")
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url.strip() if base_url else None

    def _build_client(self):
        from openai import AsyncOpenAI

        kwargs: dict[str, Any] = {"api_key": self.api_key}
        if self.base_url:
            kwargs["base_url"] = self.base_url
        return AsyncOpenAI(**kwargs)

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        try:
            client = self._build_client()
            response = await client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
            )
            content = response.choices[0].message.content if response.choices else None
            if not content:
                raise LLMError("OpenAI-compatible provider returned an empty response.")
            return str(content)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"OpenAI-compatible request failed: {exc}") from exc

    async def generate_json(self, system_prompt: str, user_prompt: str) -> Any:
        raw = await self.generate_text(system_prompt, user_prompt)
        return parse_json_payload(raw)
