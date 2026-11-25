import json
from typing import Any

from app.config import OLLAMA_MODEL, OLLAMA_TIMEOUT, OLLAMA_URL
from app.services.http import UpstreamServiceError, request_with_retries
from app.services.llm.base import (
    ChatCompletion,
    ChatUnavailableError,
    InvalidChatResponseError,
    ToolCall,
)

# A single generation is expensive; retry transport failures once, not many times.
CHAT_ATTEMPTS = 2


def _parse_tool_call(raw: Any) -> ToolCall:
    if not isinstance(raw, dict):
        raise InvalidChatResponseError("Tool call is not an object")
    function = raw.get("function")
    if not isinstance(function, dict):
        raise InvalidChatResponseError("Tool call is missing its function")
    name = function.get("name")
    if not isinstance(name, str) or not name:
        raise InvalidChatResponseError("Tool call is missing a name")

    arguments = function.get("arguments", {})
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError as exc:
            raise InvalidChatResponseError("Tool arguments are not valid JSON") from exc
    if not isinstance(arguments, dict):
        raise InvalidChatResponseError("Tool arguments are not an object")
    return ToolCall(name=name, arguments=arguments)


class OllamaChatProvider:
    """Minimal Ollama ``/api/chat`` client with tool-call support."""

    def __init__(self, url: str = OLLAMA_URL, model: str = OLLAMA_MODEL) -> None:
        self._url = url.rstrip("/")
        self._model = model

    def complete(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> ChatCompletion:
        payload: dict[str, Any] = {
            "model": self._model,
            "stream": False,
            "messages": messages,
            "options": {"temperature": 0.2},
        }
        if tools:
            payload["tools"] = tools

        try:
            response = request_with_retries(
                "POST",
                f"{self._url}/api/chat",
                json=payload,
                timeout=OLLAMA_TIMEOUT,
                attempts=CHAT_ATTEMPTS,
            )
        except UpstreamServiceError as exc:
            raise ChatUnavailableError("Ollama is unavailable") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise InvalidChatResponseError("Ollama returned invalid JSON") from exc
        if not isinstance(body, dict):
            raise InvalidChatResponseError("Ollama returned an unexpected response")
        if body.get("error"):
            raise ChatUnavailableError(f"Ollama error: {body['error']}")

        message = body.get("message")
        if not isinstance(message, dict):
            raise InvalidChatResponseError("Ollama response is missing a message")
        content = message.get("content") or ""
        if not isinstance(content, str):
            raise InvalidChatResponseError("Ollama message content is not text")
        raw_calls = message.get("tool_calls") or []
        if not isinstance(raw_calls, list):
            raise InvalidChatResponseError("Ollama tool calls are not a list")
        tool_calls = [_parse_tool_call(raw) for raw in raw_calls]
        if not content.strip() and not tool_calls:
            raise InvalidChatResponseError("Ollama returned an empty message")
        return ChatCompletion(content=content.strip(), tool_calls=tool_calls)
