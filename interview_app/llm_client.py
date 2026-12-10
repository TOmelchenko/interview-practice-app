"""OpenRouter chat-completion client (OpenAI-compatible API)."""

import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache

import openai
from openai import OpenAI

from interview_app import config

MISSING_KEY_MESSAGE = (
    "The OpenRouter API key is not set. Copy .env.example to .env, "
    "put your key in OPENROUTER_API_KEY, and restart the app."
)
EMPTY_ANSWER_MESSAGE = "The model returned an empty answer. Please try again."


class LLMError(Exception):
    """A user-friendly error. The message never contains the API key."""


@dataclass(frozen=True)
class ChatSettings:
    model: str
    temperature: float
    max_tokens: int = config.MAX_TOKENS


@dataclass(frozen=True)
class ChatResult:
    text: str
    # prompt_tokens, completion_tokens, total_tokens, cached_tokens,
    # cost (the OpenRouter charge in USD or None; only the live price test reads it)
    usage: dict = field(default_factory=dict)
    seconds: float = 0.0


@lru_cache(maxsize=1)
def _make_client(api_key: str) -> OpenAI:
    """One client for all requests with the same key, so that the requests reuse the open connection."""
    return OpenAI(
        api_key=api_key,
        base_url=config.OPENROUTER_BASE_URL,
        timeout=config.TIMEOUT_SECONDS,
        max_retries=1,  # 2 attempts in total; the timeout message says so
        default_headers={"HTTP-Referer": config.APP_URL, "X-Title": config.APP_NAME},
    )


def _clean(message: str, api_key: str) -> str:
    """Remove the key from a provider message and keep it short."""
    return message.replace(api_key, "***")[:200]


@contextmanager
def _openrouter_errors(api_key: str) -> Iterator[None]:
    """Change any OpenRouter SDK error into an LLMError with a user-friendly message."""
    try:
        yield
    except openai.AuthenticationError:
        raise LLMError("The OpenRouter API key is not valid. Check OPENROUTER_API_KEY in your .env file.") from None
    except openai.RateLimitError:
        raise LLMError("OpenRouter rate limit reached or no credits left. Wait a moment and try again.") from None
    except openai.APITimeoutError:
        raise LLMError(
            f"OpenRouter did not answer in time (2 attempts of {config.TIMEOUT_SECONDS} seconds each). Please try again."
        ) from None
    except openai.APIConnectionError:
        raise LLMError("Cannot connect to OpenRouter. Check your internet connection and try again.") from None
    except openai.APIStatusError as error:
        raise LLMError(
            f"OpenRouter returned an error (HTTP {error.status_code}): {_clean(error.message, api_key)}"
        ) from None
    except openai.APIError as error:
        raise LLMError(f"OpenRouter request failed: {_clean(error.message, api_key)}") from None


def get_completion(messages: list[dict], settings: ChatSettings) -> ChatResult:
    """Send messages to OpenRouter and return the answer. Raise LLMError on any failure."""
    api_key = config.get_api_key()
    if not api_key:
        raise LLMError(MISSING_KEY_MESSAGE)

    client = _make_client(api_key)
    start = time.perf_counter()
    with _openrouter_errors(api_key):
        response = client.chat.completions.create(
            model=settings.model,
            messages=messages,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )
    seconds = time.perf_counter() - start

    text = response.choices[0].message.content if response.choices else None
    if not text or not text.strip():
        raise LLMError(EMPTY_ANSWER_MESSAGE)

    usage = {}
    if response.usage is not None:
        details = getattr(response.usage, "prompt_tokens_details", None)
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
            "cached_tokens": getattr(details, "cached_tokens", None) or 0,
            "cost": getattr(response.usage, "cost", None),  # OpenRouter field, not in the OpenAI SDK
        }
    return ChatResult(text=text, usage=usage, seconds=seconds)


def get_transcript(audio: bytes) -> str:
    """Send a WAV recording to the OpenRouter speech-to-text API and return the text.

    The text can be empty (no speech found). Raise LLMError on any failure.
    """
    api_key = config.get_api_key()
    if not api_key:
        raise LLMError(MISSING_KEY_MESSAGE)

    client = _make_client(api_key)
    with _openrouter_errors(api_key):
        response = client.audio.transcriptions.create(
            model=config.TRANSCRIBE_MODEL,
            file=("answer.wav", audio, "audio/wav"),
            language=config.TRANSCRIBE_LANGUAGE,
            response_format="json",
        )
    return (response.text or "").strip()
