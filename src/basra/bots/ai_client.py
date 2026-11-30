"""How the AI player reaches a language model: its settings and two small web clients.

The AI player only needs one thing from a language model: send a system prompt and a
question, get text back. ``LlmClient`` is that one method, so the bot does not know which
company answers, and the tests use a fake client instead of the network.

Two kinds of service are supported, because between them they cover most providers:

- ``anthropic``: Anthropic's Messages API.
- ``openai``: the "chat completions" format that OpenAI defined and many others copied
  (OpenRouter, Groq, Together, and local servers such as Ollama or LM Studio).

The settings come from environment variables, so the API key is never in the code, in Git
or on the screen. Requests use only the standard library (``urllib``): no SDK to install.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

logger: logging.Logger = logging.getLogger(__name__)

PROVIDER_VARIABLE: str = "BASRA_AI_PROVIDER"
MODEL_VARIABLE: str = "BASRA_AI_MODEL"
KEY_VARIABLE: str = "BASRA_AI_API_KEY"
URL_VARIABLE: str = "BASRA_AI_URL"
ANSWER_SECONDS: float = 8.0
"""How long to wait for the service; after that the hard computer plays the card."""
MAX_TOKENS: int = 1024
"""Room for the reply. The answer is one short JSON object, but some models think first."""
ANTHROPIC_VERSION: str = "2026-10-21"
"""The Messages API version this client was written against."""
ERROR_SNIPPET: int = 200
"""How much of an error page to keep for the debug log."""


class Provider(Enum):
    """The kind of web service. The value is what ``BASRA_AI_PROVIDER`` is set to."""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    """OpenAI's chat completions format, which many other providers also accept."""


DEFAULT_URLS: dict[Provider, str] = {
    Provider.ANTHROPIC: "https://api.anthropic.com/v1/messages",
    Provider.OPENAI: "https://api.openai.com/v1/chat/completions",
}


class AiSetupError(ValueError):
    """The AI environment variables are set, but not completely or not correctly."""


class LlmError(Exception):
    """The language model gave no answer: no connection, an error status, or a timeout."""


@dataclass(frozen=True, slots=True)
class AiConfig:
    """Where to send the AI player's questions.

    Attributes:
        provider: The kind of service.
        model: The model's name, as the provider spells it.
        api_key: The secret key; empty for a local server. Never shown in ``repr``.
        url: The full address of the endpoint.
        timeout: Seconds to wait for an answer.
    """

    provider: Provider
    model: str
    api_key: str = field(default="", repr=False)
    url: str = ""
    timeout: float = ANSWER_SECONDS

    @property
    def description(self) -> str:
        """The model and the provider in words, without the key, e.g. for the start screen."""
        return f"{self.model} ({self.provider.value})"


def ai_config_from(env: Mapping[str, str]) -> AiConfig | None:
    """Read the AI settings from environment variables.

    Args:
        env: The environment, usually ``os.environ``.

    Returns:
        The settings, or ``None`` if ``BASRA_AI_PROVIDER`` is not set: no AI on this computer.

    Raises:
        AiSetupError: If the provider is unknown, the model is missing, or the key is
            missing for a service on the internet (``BASRA_AI_URL`` not set).
    """
    provider_text: str = env.get(PROVIDER_VARIABLE, "").strip().lower()
    if not provider_text:
        return None
    try:
        provider: Provider = Provider(provider_text)
    except ValueError:
        choices: str = " or ".join(choice.value for choice in Provider)
        message: str = f"{PROVIDER_VARIABLE} must be {choices}, not {provider_text!r}"
        raise AiSetupError(message) from None
    model: str = env.get(MODEL_VARIABLE, "").strip()
    if not model:
        raise AiSetupError(f"set {MODEL_VARIABLE} to the name of the model")
    api_key: str = env.get(KEY_VARIABLE, "").strip()
    url: str = env.get(URL_VARIABLE, "").strip()
    if not api_key and not url:
        raise AiSetupError(f"set {KEY_VARIABLE} to your API key")
    return AiConfig(provider, model, api_key, url or DEFAULT_URLS[provider])


class LlmClient(Protocol):
    """Anything that can ask a language model one question."""

    def complete(self, system: str, prompt: str) -> str:
        """Ask one question and return the model's text.

        Args:
            system: The instructions that hold for the whole game.
            prompt: This turn's question.

        Returns:
            The text of the answer.

        Raises:
            LlmError: If no answer arrives.
        """
        ...


type JsonBody = dict[str, object]
type Post = Callable[[str, Mapping[str, str], JsonBody, float], object]
"""Sends a JSON body to a URL with headers and a timeout, and returns the decoded answer."""


def post_json(url: str, headers: Mapping[str, str], body: JsonBody, timeout: float) -> object:
    """Send a POST request with a JSON body and decode the JSON answer.

    Args:
        url: The endpoint.
        headers: Extra headers, e.g. the key.
        body: The request, encoded as JSON.
        timeout: Seconds to wait for the connection and for each read.

    Returns:
        The decoded answer.

    Raises:
        LlmError: For an error status, no connection, a timeout, or an answer that is not
            JSON. The message never contains the key.
    """
    request: urllib.request.Request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        logger.debug("Error page: %s", error.read()[:ERROR_SNIPPET])
        raise LlmError(f"the service answered with status {error.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise LlmError(f"no answer from {url}: {error}") from None
    except json.JSONDecodeError:
        raise LlmError("the service's answer is not JSON") from None


def _item(container: object, key: str | int) -> object:
    """One field of decoded JSON, or a clear error if the answer has another shape."""
    if isinstance(container, dict) and isinstance(key, str) and key in container:
        return container[key]
    if isinstance(container, list) and isinstance(key, int) and 0 <= key < len(container):
        return container[key]
    raise LlmError(f"the answer has no {key!r} where it was expected")


class AnthropicClient:
    """Asks a model through Anthropic's Messages API.

    Args:
        config: The model, key, address and timeout.
        post: Sends the request; tests pass a fake instead of the network.
    """

    def __init__(self, config: AiConfig, post: Post = post_json) -> None:
        self._config: AiConfig = config
        self._post: Post = post

    def complete(self, system: str, prompt: str) -> str:
        """Ask one question and return the text blocks of the answer.

        Args:
            system: The instructions that hold for the whole game.
            prompt: This turn's question.

        Returns:
            The text of the answer. Blocks of another type, such as thinking, are skipped.

        Raises:
            LlmError: If no answer arrives, or it holds no text.
        """
        body: JsonBody = {
            "model": self._config.model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers: dict[str, str] = {"anthropic-version": ANTHROPIC_VERSION}
        if self._config.api_key:
            headers["x-api-key"] = self._config.api_key
        answer: object = self._post(self._config.url, headers, body, self._config.timeout)
        blocks: object = _item(answer, "content")
        texts: list[str] = [
            str(block["text"])
            for block in (blocks if isinstance(blocks, list) else [])
            if isinstance(block, dict) and block.get("type") == "text" and "text" in block
        ]
        if not texts:
            raise LlmError("the answer holds no text")
        return "".join(texts)


class OpenAiClient:
    """Asks a model through the chat completions format of OpenAI and compatible services.

    Args:
        config: The model, key, address and timeout.
        post: Sends the request; tests pass a fake instead of the network.
    """

    def __init__(self, config: AiConfig, post: Post = post_json) -> None:
        self._config: AiConfig = config
        self._post: Post = post

    def complete(self, system: str, prompt: str) -> str:
        """Ask one question and return the first choice's text.

        Args:
            system: The instructions that hold for the whole game.
            prompt: This turn's question.

        Returns:
            The text of the answer.

        Raises:
            LlmError: If no answer arrives, or it holds no text.
        """
        body: JsonBody = {
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        headers: dict[str, str] = {}
        if self._config.api_key:
            headers["authorization"] = f"Bearer {self._config.api_key}"
        answer: object = self._post(self._config.url, headers, body, self._config.timeout)
        text: object = _item(_item(_item(_item(answer, "choices"), 0), "message"), "content")
        if not isinstance(text, str) or not text:
            raise LlmError("the answer holds no text")
        return text


def make_client(config: AiConfig, post: Post = post_json) -> LlmClient:
    """Make the client for the configured kind of service.

    Args:
        config: The AI settings.
        post: Sends the requests; tests pass a fake instead of the network.

    Returns:
        A client for that service.
    """
    if config.provider is Provider.ANTHROPIC:
        return AnthropicClient(config, post)
    return OpenAiClient(config, post)
