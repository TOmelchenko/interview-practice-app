"""Price, live: the real OpenRouter price list and the calculated price of real requests.

OpenRouter reports its own charge in each chat reply (usage["cost"]). The app does not show it,
but these tests compare it with the price that the app calculates from the price list.
"""

import pytest

from interview_app import config, pricing
from interview_app.llm_client import ChatSettings, get_completion

# The price list needs no key and costs nothing. The chat requests cost about $0.0005 together.
# Run with: uv run pytest -m live
pytestmark = pytest.mark.live
needs_key = pytest.mark.skipif(config.get_api_key() is None, reason="OPENROUTER_API_KEY is not set")

# More than 1,024 tokens: OpenAI caches the start of such a prompt.
LONG_SYSTEM = "You help candidates prepare for data interviews. Reply with one word.\n" + "\n".join(
    f"Fact {n}: a SQL window function computes a value over a set of rows that are related to the current row."
    for n in range(80)
)


def charge_and_usage(messages: list[dict]) -> tuple[pricing.Charge, dict]:
    result = get_completion(messages, ChatSettings(config.MODEL, 0.0, max_tokens=20))
    charge = pricing.chat_charge(pricing.ANSWER, config.MODEL, result.usage)
    print(f"\n{pricing.answer_caption([charge])}, cached {result.usage['cached_tokens']}, cost {result.usage['cost']}")
    return charge, result.usage


@pytest.mark.parametrize("name", ["MODEL", "GUARD_MODEL", "TRANSCRIBE_MODEL"])
def test_price_list_has_the_app_models(name):
    prices = pricing.get_prices()
    assert prices is not None, "The OpenRouter price list is not available."
    model_prices = prices.get(getattr(config, name), {})
    assert model_prices.get("prompt", -1) > 0
    assert model_prices.get("completion", -1) >= 0


@needs_key
def test_calculated_price_equals_the_openrouter_cost():
    charge, usage = charge_and_usage([{"role": "user", "content": "Name one SQL join type. One word."}])
    assert usage["cost"] is not None, "OpenRouter sent no cost in the reply."
    assert charge.usd == pytest.approx(usage["cost"], rel=0.01)


@needs_key
def test_price_with_cached_tokens_equals_the_openrouter_cost():
    messages = [{"role": "system", "content": LONG_SYSTEM}, {"role": "user", "content": "What do the facts describe?"}]
    charge_and_usage(messages)  # fills the cache
    charge, usage = charge_and_usage(messages)
    if not usage["cached_tokens"]:
        pytest.skip("The provider used no cache for the second request.")
    assert charge.usd == pytest.approx(usage["cost"], rel=0.01)
