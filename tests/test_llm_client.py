from types import SimpleNamespace

import httpx2
import openai
import pytest

from interview_app import config, llm_client
from interview_app.llm_client import ChatSettings, LLMError, get_completion, get_transcript

KEY = "sk-or-secret-test-key"
REQUEST = httpx2.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
MESSAGES = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
AUDIO = b"RIFF fake wav bytes"


def response(status):
    return httpx2.Response(status, request=REQUEST)


def fake_response(text="Hello", usage=True, **usage_extra):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15, **usage_extra) if usage else None,
    )


class FakeOpenAI:
    """Records the constructor and create() arguments; returns or raises what the test sets."""

    last = None

    def __init__(self, **kwargs):
        self.init_kwargs = kwargs
        self.create_kwargs = None
        self.result = FakeOpenAI.next_result
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self.audio = SimpleNamespace(transcriptions=SimpleNamespace(create=self._create))
        FakeOpenAI.last = self

    def _create(self, **kwargs):
        self.create_kwargs = kwargs
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture(autouse=True)
def no_cached_client():
    """_make_client keeps one client. Each test makes its own (fake) client and leaves none behind."""
    llm_client._make_client.cache_clear()
    yield
    llm_client._make_client.cache_clear()


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)
    FakeOpenAI.next_result = fake_response()
    return FakeOpenAI


def test_request_uses_settings_and_openrouter(fake):
    get_completion(MESSAGES, ChatSettings(model="anthropic/claude-haiku-5.5", temperature=0.2))
    client = fake.last
    assert client.init_kwargs["base_url"] == "https://openrouter.ai/api/v1"
    assert client.init_kwargs["api_key"] == KEY
    assert client.init_kwargs["timeout"] == config.TIMEOUT_SECONDS
    assert client.init_kwargs["max_retries"] == 1  # after a timeout the wait is about 2 x TIMEOUT_SECONDS
    assert client.init_kwargs["default_headers"]["X-Title"] == config.APP_NAME
    assert "HTTP-Referer" in client.init_kwargs["default_headers"]
    assert client.create_kwargs["model"] == "anthropic/claude-haiku-5.5"
    assert client.create_kwargs["temperature"] == 0.2
    assert client.create_kwargs["max_tokens"] == config.MAX_TOKENS
    assert client.create_kwargs["messages"] == MESSAGES


def test_requests_reuse_one_client(fake):
    get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))
    first = fake.last
    get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))
    first.result = SimpleNamespace(text="hello")
    assert get_transcript(AUDIO) == "hello"
    assert fake.last is first


def test_custom_max_tokens(fake):
    get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0, max_tokens=100))
    assert fake.last.create_kwargs["max_tokens"] == 100


def test_result_has_text_usage_and_time(fake):
    result = get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))
    assert result.text == "Hello"
    assert result.usage == {
        "prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cached_tokens": 0, "cost": None,
    }
    assert result.seconds >= 0


def test_usage_has_cached_tokens_and_openrouter_cost(fake):
    fake.next_result = fake_response(prompt_tokens_details=SimpleNamespace(cached_tokens=8), cost=0.0000045)
    usage = get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7)).usage
    assert usage["cached_tokens"] == 8
    assert usage["cost"] == 0.0000045


def test_cached_tokens_none_counts_as_zero(fake):
    fake.next_result = fake_response(prompt_tokens_details=SimpleNamespace(cached_tokens=None))
    assert get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7)).usage["cached_tokens"] == 0


def test_missing_usage_gives_empty_dict(fake):
    fake.next_result = fake_response(usage=False)
    assert get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7)).usage == {}


def test_missing_key_raises_without_request(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(llm_client, "OpenAI", lambda **kw: pytest.fail("no client expected"))
    with pytest.raises(LLMError, match="not set"):
        get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))


@pytest.mark.parametrize(
    "error, expected",
    [
        (openai.AuthenticationError("bad key " + KEY, response=response(401), body=None), "not valid"),
        (openai.RateLimitError("slow down", response=response(429), body=None), "rate limit"),
        (openai.APITimeoutError(request=REQUEST), "2 attempts of 60 seconds"),
        (openai.APIConnectionError(request=REQUEST), "Cannot connect"),
        (openai.NotFoundError("model x not found, key " + KEY, response=response(404), body=None), "HTTP 404"),
        (openai.APIError("strange " + KEY, REQUEST, body=None), "request failed"),
    ],
)
def test_errors_map_to_llm_error_without_key(fake, error, expected):
    fake.next_result = error
    with pytest.raises(LLMError) as info:
        get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))
    assert expected in str(info.value)
    assert KEY not in str(info.value)
    assert info.value.__cause__ is None


@pytest.mark.parametrize("text", [None, "", "   "])
def test_empty_answer_raises(fake, text):
    fake.next_result = fake_response(text=text)
    with pytest.raises(LLMError, match="empty"):
        get_completion(MESSAGES, ChatSettings(model="m/x", temperature=0.7))


# --- Speech to text ------------------------------------------------------------------


def test_transcript_request_uses_dictation_settings(fake):
    fake.next_result = SimpleNamespace(text=" A CTE is a named subquery. ")
    assert get_transcript(AUDIO) == "A CTE is a named subquery."
    client = fake.last
    assert client.init_kwargs["base_url"] == "https://openrouter.ai/api/v1"
    assert client.init_kwargs["api_key"] == KEY
    assert client.create_kwargs["model"] == config.TRANSCRIBE_MODEL
    assert client.create_kwargs["language"] == config.TRANSCRIBE_LANGUAGE
    assert client.create_kwargs["response_format"] == "json"
    assert client.create_kwargs["file"] == ("answer.wav", AUDIO, "audio/wav")


@pytest.mark.parametrize("text", [None, "", "   "])
def test_transcript_without_speech_is_empty_string(fake, text):
    fake.next_result = SimpleNamespace(text=text)
    assert get_transcript(AUDIO) == ""


def test_transcript_missing_key_raises_without_request(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(llm_client, "OpenAI", lambda **kw: pytest.fail("no client expected"))
    with pytest.raises(LLMError, match="not set"):
        get_transcript(AUDIO)


@pytest.mark.parametrize(
    "error, expected",
    [
        (openai.AuthenticationError("bad key " + KEY, response=response(401), body=None), "not valid"),
        (openai.NotFoundError("no allowed endpoints, key " + KEY, response=response(404), body=None), "HTTP 404"),
        (openai.RateLimitError("no credits", response=response(429), body=None), "rate limit"),
        (openai.APITimeoutError(request=REQUEST), "2 attempts of 60 seconds"),
        (openai.APIConnectionError(request=REQUEST), "Cannot connect"),
    ],
)
def test_transcript_errors_map_to_llm_error_without_key(fake, error, expected):
    fake.next_result = error
    with pytest.raises(LLMError) as info:
        get_transcript(AUDIO)
    assert expected in str(info.value)
    assert KEY not in str(info.value)
