"""LLM clients. The LLM only maps text to JSON; it never sees market data."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Protocol

import httpx
import openai

from sol_core.errors import LLMUnavailable


class LLMClient(Protocol):
    model: str

    def complete_json(self, system: str, user: str, json_schema: dict) -> str: ...


class OpenAICompatClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout_s: float = 20.0, http: httpx.Client | None = None):
        self.model = model
        self._client = openai.OpenAI(base_url=base_url, api_key=api_key, timeout=timeout_s, max_retries=0,
                                     http_client=http or httpx.Client(timeout=timeout_s))

    def complete_json(self, system: str, user: str, json_schema: dict) -> str:
        try:
            r = self._client.chat.completions.create(
                model=self.model,
                temperature=0,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format={"type": "json_schema", "json_schema": {"name": "compiler_output", "schema": json_schema, "strict": False}},
            )
        except (openai.APIError, httpx.HTTPError) as e:
            raise LLMUnavailable(f"{type(e).__name__}: {str(getattr(e, 'message', e))[:300]}") from None
        content = r.choices[0].message.content if r.choices else None
        if not content:
            raise LLMUnavailable("empty completion")
        return content


class FakeLLMClient:
    def __init__(self, responses: list[str], model: str = "fake"):
        self.responses, self.model = list(responses), model
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system: str, user: str, json_schema: dict) -> str:
        self.calls.append((system, user))
        if not self.responses:
            raise LLMUnavailable("fake client exhausted")
        return self.responses.pop(0)


def llm_from_env(env: Mapping[str, str] = os.environ) -> LLMClient | None:
    key = env.get("LLM_API_KEY", "")
    if not key:
        return None
    return OpenAICompatClient(env.get("LLM_BASE_URL", "https://openrouter.ai/api/v1"), key, env.get("LLM_MODEL", ""))
