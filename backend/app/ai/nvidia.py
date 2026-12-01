"""NVIDIA API Catalog adapter using its OpenAI-compatible chat endpoint."""
import httpx
from typing import Optional

from app.ai.contracts import LLMCompletionRequest, LLMCompletionResponse, LLMProviderError
from app.config import LLMSettings


class NvidiaLLMProvider:
    def __init__(self, settings: LLMSettings, client: Optional[httpx.Client] = None):
        self._settings = settings
        self._client = client or httpx.Client(timeout=settings.timeout_seconds)

    def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        if not self._settings.enabled:
            raise LLMProviderError("LLM_NOT_CONFIGURED")
        try:
            response = self._client.post(
                f"{self._settings.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._settings.api_key}"},
                json={
                    "model": self._settings.model,
                    "messages": [{"role": message.role, "content": message.content} for message in request.messages],
                    "max_tokens": self._settings.max_output_tokens,
                    "response_format": {"type": "json_object"},
                    "chat_template_kwargs": {"enable_thinking": False},
                },
            )
        except httpx.TimeoutException as exc:
            raise LLMProviderError("LLM_TEMPORARILY_UNAVAILABLE") from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError("LLM_TEMPORARILY_UNAVAILABLE") from exc
        if response.status_code in (401, 403):
            raise LLMProviderError("LLM_CONFIGURATION_ERROR")
        if response.status_code == 429 or response.status_code >= 500:
            raise LLMProviderError("LLM_TEMPORARILY_UNAVAILABLE")
        if response.is_error:
            raise LLMProviderError("LLM_INVALID_RESPONSE")
        try:
            content = response.json()["choices"][0]["message"]["content"]
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            raise LLMProviderError("LLM_INVALID_RESPONSE") from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("LLM_INVALID_RESPONSE")
        return LLMCompletionResponse(content=content)
