import json

import httpx
import pytest

from sol_core.compiler.llm import FakeLLMClient, OpenAICompatClient, llm_from_env
from sol_core.errors import LLMUnavailable


def chat_completion(content: str) -> dict:
    return {"id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}]}


def test_fake_client_sequence():
    c = FakeLLMClient(['{"a":1}', '{"a":2}'])
    assert c.complete_json("s", "u", {}) == '{"a":1}'
    assert c.complete_json("s", "u", {}) == '{"a":2}'
    assert len(c.calls) == 2


def test_openai_compat_sends_schema(respx_mock):
    route = respx_mock.post("https://llm.test/v1/chat/completions").respond(200, json=chat_completion('{"ok":true}'))
    out = OpenAICompatClient("https://llm.test/v1", "k", "m").complete_json("s", "u", {"type": "object"})
    body = json.loads(route.calls.last.request.content)
    assert out == '{"ok":true}' and body["response_format"]["type"] == "json_schema" and body["temperature"] == 0
    assert body["messages"][0] == {"role": "system", "content": "s"}


def test_openai_compat_timeout_raises(respx_mock):
    respx_mock.post("https://llm.test/v1/chat/completions").mock(side_effect=httpx.ReadTimeout("t"))
    with pytest.raises(LLMUnavailable):
        OpenAICompatClient("https://llm.test/v1", "k", "m").complete_json("s", "u", {})


def test_openai_compat_500_raises(respx_mock):
    respx_mock.post("https://llm.test/v1/chat/completions").respond(500, json={"error": {"message": "x"}})
    with pytest.raises(LLMUnavailable):
        OpenAICompatClient("https://llm.test/v1", "k", "m").complete_json("s", "u", {})


def test_llm_from_env_none_without_key():
    assert llm_from_env({"LLM_API_KEY": ""}) is None
