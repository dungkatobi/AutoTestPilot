"""Base LLM client interface and shared helpers."""

import json
import re
from abc import ABC, abstractmethod
from typing import Any


class LLMError(RuntimeError):
    """Raised when an LLM provider call fails or returns unparseable output."""


def strip_markdown_fences(text: str) -> str:
    """Remove leading/trailing markdown code fences from an LLM response."""
    cleaned = (text or "").strip()
    fence_match = re.match(r"^```(?:[a-zA-Z0-9_-]+)?\s*\n([\s\S]*?)\n```$", cleaned)
    if fence_match:
        return fence_match.group(1).strip()
    cleaned = re.sub(r"^```(?:[a-zA-Z0-9_-]+)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def parse_json_payload(raw_text: str) -> Any:
    """Parse JSON from an LLM response, stripping markdown fences if present."""
    cleaned = strip_markdown_fences(raw_text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Try extracting the first JSON array or object
        array_match = re.search(r"(\[[\s\S]*\])", cleaned)
        if array_match:
            try:
                return json.loads(array_match.group(1))
            except json.JSONDecodeError:
                pass
        obj_match = re.search(r"(\{[\s\S]*\})", cleaned)
        if obj_match:
            try:
                return json.loads(obj_match.group(1))
            except json.JSONDecodeError:
                pass
        raise LLMError(f"LLM returned invalid JSON: {cleaned[:200]}")


class BaseLLMClient(ABC):
    """Abstract async LLM client."""

    @abstractmethod
    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate plain text or code from system and user prompts."""

    async def generate_json(self, system_prompt: str, user_prompt: str) -> Any:
        """Generate and parse JSON from system and user prompts."""
        raw = await self.generate_text(system_prompt, user_prompt)
        return parse_json_payload(raw)
