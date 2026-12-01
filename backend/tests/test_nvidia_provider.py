import json

import httpx

from app.ai.contracts import ChatMessage, LLMCompletionRequest
from app.ai.nvidia import NvidiaLLMProvider
from app.config import LLMSettings


def test_nvidia_provider_sends_openai_compatible_completion_request():
    observed: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers["authorization"]
        observed["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"summary":"Kanıtla uyumlu açıklama."}'}}]})

    provider = NvidiaLLMProvider(
        LLMSettings("nvidia", "test-only-key", "https://integrate.api.nvidia.com/v1", "meta/llama-3.1-8b-instruct", 45.0, 900),
        httpx.Client(transport=httpx.MockTransport(handler)),
    )

    response = provider.complete(
        LLMCompletionRequest(
            messages=(ChatMessage("system", "Kanıta bağlı kal."), ChatMessage("user", "10 kayıt.")),
            response_schema={"type": "object"},
        )
    )

    assert response.content == '{"summary":"Kanıtla uyumlu açıklama."}'
    assert observed == {
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "authorization": "Bearer test-only-key",
        "payload": {
            "model": "meta/llama-3.1-8b-instruct",
            "messages": [
                {"role": "system", "content": "Kanıta bağlı kal."},
                {"role": "user", "content": "10 kayıt."},
            ],
            "max_tokens": 900,
            "response_format": {"type": "json_object"},
            "chat_template_kwargs": {"enable_thinking": False},
        },
    }
