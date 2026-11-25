"""Provider boundary for the travel chatbot.

The rest of the application depends on this tiny protocol rather than on
Ollama, so a second provider can be added without changing chat orchestration.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ChatCompletion:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class ChatProvider(Protocol):
    def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> ChatCompletion: ...


class ChatUnavailableError(RuntimeError):
    """The chat provider is unreachable or has no usable model."""


class InvalidChatResponseError(RuntimeError):
    """The provider responded in a shape the chatbot cannot use."""
