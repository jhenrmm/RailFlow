import pytest

from app.services.http import UpstreamServiceError
from app.services.llm import ollama
from app.services.llm.base import ChatUnavailableError, InvalidChatResponseError


class Response:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


def test_parses_tool_calls_and_string_arguments(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "request_with_retries",
        lambda *args, **kwargs: Response(
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "function": {
                                "name": "get_saved_analysis",
                                "arguments": '{"analysis_id": 4}',
                            }
                        }
                    ],
                }
            }
        ),
    )

    completion = ollama.OllamaChatProvider().complete([], [])

    assert completion.content == ""
    assert len(completion.tool_calls) == 1
    assert completion.tool_calls[0].name == "get_saved_analysis"
    assert completion.tool_calls[0].arguments == {"analysis_id": 4}


def test_parses_plain_text_completion(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "request_with_retries",
        lambda *args, **kwargs: Response({"message": {"content": "  Travel safely.  "}}),
    )

    completion = ollama.OllamaChatProvider().complete([], [])

    assert completion.content == "Travel safely."
    assert completion.tool_calls == []


def test_reports_unavailable_on_ollama_error(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "request_with_retries",
        lambda *args, **kwargs: Response({"error": "model not found"}),
    )

    with pytest.raises(ChatUnavailableError):
        ollama.OllamaChatProvider().complete([], [])


def test_reports_unavailable_on_transport_error(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "request_with_retries",
        lambda *args, **kwargs: (_ for _ in ()).throw(UpstreamServiceError("down")),
    )

    with pytest.raises(ChatUnavailableError):
        ollama.OllamaChatProvider().complete([], [])


@pytest.mark.parametrize(
    "message",
    [
        {"content": ""},
        {"content": "answer", "tool_calls": "not-a-list"},
        {"content": "answer", "tool_calls": [{"function": {"name": "", "arguments": {}}}]},
        {"content": "answer", "tool_calls": [{"function": {"name": "x", "arguments": "[]"}}]},
        {"content": "answer", "tool_calls": [{"function": {"name": "x", "arguments": "{bad"}}]},
    ],
)
def test_rejects_malformed_provider_messages(monkeypatch, message):
    monkeypatch.setattr(
        ollama, "request_with_retries", lambda *args, **kwargs: Response({"message": message})
    )

    with pytest.raises(InvalidChatResponseError):
        ollama.OllamaChatProvider().complete([], [])
