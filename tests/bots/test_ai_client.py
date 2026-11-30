"""Tests for the AI settings and the two web clients. No test reaches the internet.

The clients get a fake ``post``; ``post_json`` itself is tested against a small server on
this computer (127.0.0.1), so the real ``urllib`` code runs without any provider.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from basra.bots.ai_client import (
    ANTHROPIC_VERSION,
    DEFAULT_URLS,
    AiConfig,
    AiSetupError,
    AnthropicClient,
    JsonBody,
    LlmError,
    OpenAiClient,
    Provider,
    ai_config_from,
    make_client,
    post_json,
)

SECRET: str = "sk-test-not-a-real-key"


class FakePost:
    """Records each request and gives back a chosen answer."""

    def __init__(self, answer: object) -> None:
        self.answer: object = answer
        self.calls: list[tuple[str, dict[str, str], JsonBody, float]] = []

    def __call__(
        self, url: str, headers: Mapping[str, str], body: JsonBody, timeout: float
    ) -> object:
        """Record the request and answer."""
        self.calls.append((url, dict(headers), body, timeout))
        return self.answer


# --- Settings from the environment ---------------------------------------------------


def test_no_provider_means_no_ai() -> None:
    assert ai_config_from({}) is None
    assert ai_config_from({"BASRA_AI_PROVIDER": "  "}) is None


def test_a_complete_setting_for_each_provider() -> None:
    for provider in Provider:
        config = ai_config_from(
            {
                "BASRA_AI_PROVIDER": f" {provider.value.upper()} ",
                "BASRA_AI_MODEL": "some-model",
                "BASRA_AI_API_KEY": SECRET,
            }
        )
        assert config == AiConfig(provider, "some-model", SECRET, DEFAULT_URLS[provider])


def test_a_local_server_needs_no_key() -> None:
    config = ai_config_from(
        {
            "BASRA_AI_PROVIDER": "openai",
            "BASRA_AI_MODEL": "local-model",
            "BASRA_AI_URL": "http://localhost:11434/v1/chat/completions",
        }
    )
    assert config is not None
    assert config.api_key == ""
    assert config.url == "http://localhost:11434/v1/chat/completions"


@pytest.mark.parametrize(
    ("env", "problem"),
    [
        ({"BASRA_AI_PROVIDER": "gemini"}, "must be anthropic or openai, not 'gemini'"),
        ({"BASRA_AI_PROVIDER": "anthropic"}, "set BASRA_AI_MODEL"),
        ({"BASRA_AI_PROVIDER": "openai", "BASRA_AI_MODEL": "m"}, "set BASRA_AI_API_KEY"),
    ],
)
def test_an_incomplete_setting_says_what_is_missing(env: dict[str, str], problem: str) -> None:
    with pytest.raises(AiSetupError, match=problem):
        ai_config_from(env)


def test_the_key_never_shows_in_the_settings_text() -> None:
    config: AiConfig = AiConfig(Provider.ANTHROPIC, "m", SECRET, "https://example.invalid")
    assert SECRET not in repr(config)
    assert SECRET not in config.description
    assert config.description == "m (anthropic)"


# --- The two clients -----------------------------------------------------------------


def anthropic_config(key: str = SECRET) -> AiConfig:
    return AiConfig(Provider.ANTHROPIC, "claude-test", key, DEFAULT_URLS[Provider.ANTHROPIC])


def openai_config(key: str = SECRET) -> AiConfig:
    return AiConfig(Provider.OPENAI, "gpt-test", key, DEFAULT_URLS[Provider.OPENAI])


def test_the_anthropic_request_and_its_text_blocks() -> None:
    post: FakePost = FakePost(
        {
            "content": [
                {"type": "thinking", "thinking": "The ten takes two cards."},
                {"type": "text", "text": '{"card": "10H"}'},
            ]
        }
    )
    assert AnthropicClient(anthropic_config(), post).complete("rules", "turn") == '{"card": "10H"}'
    url, headers, body, timeout = post.calls[0]
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers == {"anthropic-version": ANTHROPIC_VERSION, "x-api-key": SECRET}
    assert body["model"] == "claude-test"
    assert body["system"] == "rules"
    assert body["messages"] == [{"role": "user", "content": "turn"}]
    assert timeout == 8.0


def test_the_openai_request_and_its_first_choice() -> None:
    post: FakePost = FakePost({"choices": [{"message": {"content": '{"card": "KS"}'}}]})
    assert OpenAiClient(openai_config(), post).complete("rules", "turn") == '{"card": "KS"}'
    url, headers, body, _ = post.calls[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert headers == {"authorization": f"Bearer {SECRET}"}
    assert body["messages"] == [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "turn"},
    ]


def test_without_a_key_no_key_header_is_sent() -> None:
    post: FakePost = FakePost({"choices": [{"message": {"content": "x"}}]})
    OpenAiClient(openai_config(key=""), post).complete("rules", "turn")
    assert post.calls[0][1] == {}
    post = FakePost({"content": [{"type": "text", "text": "x"}]})
    AnthropicClient(anthropic_config(key=""), post).complete("rules", "turn")
    assert "x-api-key" not in post.calls[0][1]


@pytest.mark.parametrize(
    "answer",
    [{}, {"content": "text"}, {"content": []}, {"content": [{"type": "thinking"}]}, []],
)
def test_an_anthropic_answer_without_text_is_an_error(answer: object) -> None:
    with pytest.raises(LlmError):
        AnthropicClient(anthropic_config(), FakePost(answer)).complete("rules", "turn")


@pytest.mark.parametrize(
    "answer",
    [
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {"content": None}}]},
        {"choices": [{"message": {"content": ""}}]},
    ],
)
def test_an_openai_answer_without_text_is_an_error(answer: object) -> None:
    with pytest.raises(LlmError):
        OpenAiClient(openai_config(), FakePost(answer)).complete("rules", "turn")


def test_the_factory_picks_the_client_for_the_provider() -> None:
    assert isinstance(make_client(anthropic_config()), AnthropicClient)
    assert isinstance(make_client(openai_config()), OpenAiClient)


# --- post_json against a server on this computer -------------------------------------


class LocalHandler(BaseHTTPRequestHandler):
    """Answers like a provider would: by path, with JSON, an error, or slowly."""

    received: list[tuple[str, dict[str, str], object]] = []  # noqa: RUF012 (shared on purpose)

    def do_POST(self) -> None:
        """Answer one request."""
        length: int = int(self.headers["content-length"])
        body: object = json.loads(self.rfile.read(length))
        headers: dict[str, str] = {name.lower(): value for name, value in self.headers.items()}
        LocalHandler.received.append((self.path, headers, body))
        if self.path == "/slow":
            time.sleep(1.0)
        status, text = {
            "/ok": (200, '{"answer": 42}'),
            "/denied": (401, '{"error": "invalid key"}'),
            "/broken": (200, "not json"),
        }.get(self.path, (200, "{}"))
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, format: str, *args: object) -> None:
        """Keep the test output quiet."""


@pytest.fixture
def local_server() -> Iterator[str]:
    server: ThreadingHTTPServer = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
    thread: threading.Thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_post_json_sends_json_and_decodes_the_answer(local_server: str) -> None:
    LocalHandler.received.clear()
    answer: object = post_json(f"{local_server}/ok", {"x-api-key": SECRET}, {"a": 1}, 2.0)
    assert answer == {"answer": 42}
    path, headers, body = LocalHandler.received[0]
    assert path == "/ok"
    assert headers["x-api-key"] == SECRET
    assert headers["content-type"] == "application/json"
    assert body == {"a": 1}


def test_an_error_status_is_an_error_without_the_key(local_server: str) -> None:
    with pytest.raises(LlmError, match="status 401") as caught:
        post_json(f"{local_server}/denied", {"x-api-key": SECRET}, {}, 2.0)
    assert SECRET not in str(caught.value)


def test_an_answer_that_is_not_json_is_an_error(local_server: str) -> None:
    with pytest.raises(LlmError, match="not JSON"):
        post_json(f"{local_server}/broken", {}, {}, 2.0)


def test_a_slow_answer_is_given_up_after_the_timeout(local_server: str) -> None:
    started: float = time.monotonic()
    with pytest.raises(LlmError, match="no answer"):
        post_json(f"{local_server}/slow", {}, {}, 0.2)
    assert time.monotonic() - started < 0.9


def test_no_server_at_all_is_an_error() -> None:
    # Port 9 (discard) on this computer: nothing listens there in a test run.
    with pytest.raises(LlmError, match="no answer"):
        post_json("http://127.0.0.1:9/none", {}, {}, 1.0)
