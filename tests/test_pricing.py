"""Price list and price calculation. The models endpoint and the clock are faked: no network."""

import io
import json
import logging
from types import SimpleNamespace

import pytest

from interview_app import config, pricing
from interview_app.pricing import ANSWER, DICTATION, OUTPUT_CHECK, Charge

MINI = {"prompt": 0.00000015, "completion": 0.0000006, "input_cache_read": 0.000000075}
WHISPER = {"prompt": 0.00000333, "completion": 0.0}
PRICES = {config.MODEL: MINI, config.TRANSCRIBE_MODEL: WHISPER}

MODELS_REPLY = {
    "data": [
        {
            "id": "openai/gpt-4o-mini",
            "pricing": {"prompt": "0.00000015", "completion": "0.0000006", "input_cache_read": "0.000000075"},
        },
        {
            "id": "openai/big-model",
            "pricing": {"prompt": "0.000016", "completion": "0.00006", "overrides": [{"min_prompt_tokens": 272000}]},
        },
        {"id": "openrouter/auto", "pricing": {"prompt": "-1", "completion": "-1"}},
    ]
}


class FakeEndpoint:
    """Replaces urlopen. Set .reply to a dict, raw bytes, or an exception."""

    def __init__(self):
        self.reply = MODELS_REPLY
        self.calls = []

    def __call__(self, url, timeout):
        self.calls.append((url, timeout))
        if isinstance(self.reply, Exception):
            raise self.reply
        data = self.reply if isinstance(self.reply, bytes) else json.dumps(self.reply).encode()
        return io.BytesIO(data)


@pytest.fixture(autouse=True)
def empty_cache(monkeypatch):
    monkeypatch.setattr(pricing, "_cache", {"prices": None, "fetched": None, "failed": None})


@pytest.fixture
def clock(monkeypatch):
    fake = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(pricing, "time", SimpleNamespace(monotonic=lambda: fake.now))
    return fake


@pytest.fixture
def endpoint(monkeypatch, clock):
    fake = FakeEndpoint()
    monkeypatch.setattr(pricing, "urlopen", fake)
    return fake


@pytest.fixture
def prices(monkeypatch):
    monkeypatch.setattr(pricing, "get_prices", lambda: PRICES)


# --- Price list -------------------------------------------------------------------------


def test_list_keeps_string_prices_as_floats_and_ignores_overrides(endpoint):
    prices = pricing.get_prices()
    assert prices["openai/gpt-4o-mini"] == MINI
    assert prices["openai/big-model"] == {"prompt": 0.000016, "completion": 0.00006}
    assert prices["openrouter/auto"] == {"prompt": -1.0, "completion": -1.0}
    assert endpoint.calls == [(config.PRICES_URL, config.PRICES_TIMEOUT_SECONDS)]


def test_bad_entries_are_skipped_and_other_prices_stay(endpoint):
    endpoint.reply = {
        "data": [
            MODELS_REPLY["data"][0],
            {"id": "vendor/no-price", "pricing": None},
            {"id": "vendor/missing-price"},
            {"pricing": {"prompt": "0.000001", "completion": "0.000002"}},  # no "id"
        ]
    }
    prices = pricing.get_prices()
    assert prices == {"openai/gpt-4o-mini": MINI}


def test_second_call_in_the_cache_time_makes_no_request(endpoint, clock):
    pricing.get_prices()
    clock.now += config.PRICE_CACHE_SECONDS - 1
    assert pricing.get_prices()["openai/gpt-4o-mini"] == MINI
    assert len(endpoint.calls) == 1


def test_call_after_the_cache_time_makes_a_request(endpoint, clock):
    pricing.get_prices()
    clock.now += config.PRICE_CACHE_SECONDS
    endpoint.reply = {"data": [{"id": "openai/gpt-4o-mini", "pricing": {"prompt": "0.0000002", "completion": "0.0000008"}}]}
    assert pricing.get_prices()["openai/gpt-4o-mini"] == {"prompt": 0.0000002, "completion": 0.0000008}
    assert len(endpoint.calls) == 2


def test_failed_refresh_keeps_the_old_list_and_waits(endpoint, clock, caplog):
    pricing.get_prices()
    clock.now += config.PRICE_CACHE_SECONDS
    endpoint.reply = TimeoutError("timed out")
    with caplog.at_level(logging.WARNING):
        assert pricing.get_prices()["openai/gpt-4o-mini"] == MINI
    assert "price list is not available" in caplog.text
    assert len(endpoint.calls) == 2

    clock.now += config.PRICE_RETRY_SECONDS - 1
    assert pricing.get_prices()["openai/gpt-4o-mini"] == MINI
    assert len(endpoint.calls) == 2

    clock.now += 1
    endpoint.reply = MODELS_REPLY
    pricing.get_prices()
    assert len(endpoint.calls) == 3


@pytest.mark.parametrize(
    "reply",
    [TimeoutError("timed out"), OSError("no network"), b"<html>not json</html>", {"error": "no data"}],
    ids=["timeout", "network", "invalid-json", "no-data"],
)
def test_failure_with_no_list_returns_none(endpoint, reply):
    endpoint.reply = reply
    assert pricing.get_prices() is None


# --- Price of a request -------------------------------------------------------------------


def test_chat_price_without_cached_tokens(prices):
    charge = pricing.chat_charge(ANSWER, config.MODEL, {"prompt_tokens": 1000, "completion_tokens": 200})
    assert charge == Charge(ANSWER, pytest.approx(0.00027), 1000, 200)
    assert pricing.format_usd(charge.usd) == "$0.000270"


def test_chat_price_with_cached_tokens(prices):
    usage = {"prompt_tokens": 2000, "completion_tokens": 200, "cached_tokens": 1000}
    charge = pricing.chat_charge(ANSWER, config.MODEL, usage)
    assert charge.usd == pytest.approx(0.000345)
    assert pricing.format_usd(charge.usd) == "$0.000345"


def test_cached_tokens_use_the_input_price_when_no_cache_price(monkeypatch):
    monkeypatch.setattr(pricing, "get_prices", lambda: {"m/x": {"prompt": 0.000001, "completion": 0.000002}})
    usage = {"prompt_tokens": 100, "completion_tokens": 10, "cached_tokens": 50}
    assert pricing.chat_charge(OUTPUT_CHECK, "m/x", usage).usd == pytest.approx(100 * 0.000001 + 10 * 0.000002)


@pytest.mark.parametrize(
    "price_list, model",
    [
        (None, config.MODEL),
        (PRICES, "unknown/model"),
        ({"m/x": {"prompt": -1.0, "completion": -1.0}}, "m/x"),
        ({"m/x": {"prompt": 0.000001}}, "m/x"),
    ],
    ids=["no-list", "unknown-model", "variable-price", "no-output-price"],
)
def test_chat_price_not_available(monkeypatch, price_list, model):
    monkeypatch.setattr(pricing, "get_prices", lambda: price_list)
    charge = pricing.chat_charge(ANSWER, model, {"prompt_tokens": 1000, "completion_tokens": 200})
    assert charge == Charge(ANSWER, None, 1000, 200)


def test_chat_price_without_token_counts(prices):
    assert pricing.chat_charge(ANSWER, config.MODEL, {}) == Charge(ANSWER, None)


def test_dictation_price(prices):
    charge = pricing.dictation_charge(30)
    assert charge == Charge(DICTATION, pytest.approx(0.0000999), seconds=30)
    assert pricing.format_usd(charge.usd) == "$0.000100"


def test_dictation_price_without_length(prices):
    assert pricing.dictation_charge(None) == Charge(DICTATION, None)


def test_small_price_has_6_decimal_places():
    assert pricing.format_usd(0.0000027) == "$0.000003"


# --- Texts ---------------------------------------------------------------------------------

ANSWER_CHARGE = Charge(ANSWER, 0.00027, 1000, 200)
CHECK_CHARGE = Charge(OUTPUT_CHECK, 0.000072, 400, 20)


def test_caption_for_an_answer():
    assert pricing.answer_caption([ANSWER_CHARGE]) == "Price: $0.000270 · 1,000 input + 200 output tokens"


def test_caption_for_an_answer_with_the_output_check():
    assert pricing.answer_caption([ANSWER_CHARGE, CHECK_CHARGE]) == (
        "Price: $0.000342 · answer $0.000270 (1,000 input + 200 output tokens)"
        " · output check $0.000072 (400 input + 20 output tokens)"
    )


def test_caption_when_the_price_is_not_available():
    assert pricing.answer_caption([Charge(ANSWER, None, 1000, 200)]) == (
        "Price: not available · 1,000 input + 200 output tokens"
    )
    assert pricing.answer_caption([Charge(ANSWER, None)]) == "Price: not available"


def test_caption_when_only_the_check_price_is_not_available():
    assert pricing.answer_caption([ANSWER_CHARGE, Charge(OUTPUT_CHECK, None, 400, 20)]) == (
        "Price: not available · answer $0.000270 (1,000 input + 200 output tokens)"
        " · output check not available (400 input + 20 output tokens)"
    )


def test_total_for_an_interview_with_dictation():
    charges = [ANSWER_CHARGE, ANSWER_CHARGE, Charge(DICTATION, 0.0000999, seconds=30)]
    assert pricing.format_usd(pricing.total_usd(charges)) == "$0.000640"
    assert pricing.total_lines(charges) == ["Answers: $0.000540 (2 requests)", "Dictation: $0.000100 (1 recording, 30 seconds)"]


def test_total_with_output_checks():
    assert pricing.total_lines([ANSWER_CHARGE, CHECK_CHARGE]) == [
        "Answers: $0.000270 (1 request)",
        "Output checks: $0.000072 (1 request)",
    ]


def test_total_counts_requests_with_no_price():
    charges = [ANSWER_CHARGE, Charge(ANSWER, None, 1000, 200), Charge(DICTATION, None)]
    assert pricing.total_usd(charges) == pytest.approx(0.00027)
    assert pricing.total_lines(charges) == [
        "Answers: $0.000270 (2 requests)",
        "Dictation: $0.000000 (1 recording, 0 seconds)",
        "No price for 2 requests.",
    ]
