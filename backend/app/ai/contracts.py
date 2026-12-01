"""Provider-independent contracts for evidence-only LLM completions."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class LLMCompletionRequest:
    messages: tuple[ChatMessage, ...]
    response_schema: dict


@dataclass(frozen=True)
class LLMCompletionResponse:
    content: str


class LLMProviderError(RuntimeError):
    """A safe provider failure; it never includes secret credentials."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class LLMProvider(Protocol):
    def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        ...
