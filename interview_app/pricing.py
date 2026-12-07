"""Request prices from the OpenRouter price list. No Streamlit here.

The price list comes from the OpenRouter models endpoint. A price is in US dollars
for each token (for the speech-to-text model: for each second of audio).
"""

import json
import logging
import time
from dataclasses import dataclass
from urllib.request import urlopen

from interview_app import config

logger = logging.getLogger(__name__)

ANSWER = "answer"
OUTPUT_CHECK = "output_check"
DICTATION = "dictation"

# Request kind -> (label in the price line below an answer, label in the sidebar)
LABELS = {
    ANSWER: ("answer", "Answers"),
    OUTPUT_CHECK: ("output check", "Output checks"),
    DICTATION: ("dictation", "Dictation"),
}

# One list for all browser sessions of the server: the prices are the same for all users.
# "fetched" and "failed" are time.monotonic() values of the last success and the last failure.
_cache: dict = {"prices": None, "fetched": None, "failed": None}


@dataclass(frozen=True)
class Charge:
    kind: str  # ANSWER, OUTPUT_CHECK, or DICTATION
    usd: float | None  # None: no price available
    input_tokens: int | None = None
    output_tokens: int | None = None
    seconds: float | None = None


def _number(value) -> float | None:
    """The price as a float, or None for other values (for example the "overrides" list)."""
    if not isinstance(value, str):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _fetch_prices() -> dict[str, dict[str, float]]:
    """Get the price list from OpenRouter. Raise on any failure."""
    with urlopen(config.PRICES_URL, timeout=config.PRICES_TIMEOUT_SECONDS) as response:
        models = json.load(response)["data"]
    prices = {}
    for model in models:
        raw = model.get("pricing")
        if "id" not in model or not isinstance(raw, dict):
            continue  # one bad entry must not remove all prices
        values = {name: _number(value) for name, value in raw.items()}
        prices[model["id"]] = {name: value for name, value in values.items() if value is not None}
    return prices


def get_prices() -> dict[str, dict[str, float]] | None:
    """Return the price list (model ID -> price name -> USD), or None when it is not available.

    The list stays in memory for PRICE_CACHE_SECONDS. After a failure, the old list stays,
    and the next attempt waits PRICE_RETRY_SECONDS.
    """
    now = time.monotonic()
    fresh = _cache["fetched"] is not None and now - _cache["fetched"] < config.PRICE_CACHE_SECONDS
    waiting = _cache["failed"] is not None and now - _cache["failed"] < config.PRICE_RETRY_SECONDS
    if not fresh and not waiting:
        try:
            _cache["prices"] = _fetch_prices()
            _cache["fetched"], _cache["failed"] = now, None
        except Exception as error:  # the price list must never stop the interview
            _cache["failed"] = now
            logger.warning("The OpenRouter price list is not available: %s", error)
    return _cache["prices"]


def _model_prices(model: str) -> dict[str, float]:
    return (get_prices() or {}).get(model, {})


def _valid(*prices: float | None) -> bool:
    """True when every price is known. A negative price (-1) means a variable price."""
    return all(price is not None and price >= 0 for price in prices)


def chat_charge(kind: str, model: str, usage: dict) -> Charge:
    """Price of an interview or guard model request, from the token counts of the reply."""
    input_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if input_tokens is None or output_tokens is None:
        return Charge(kind, None)

    prices = _model_prices(model)
    prompt, completion = prices.get("prompt"), prices.get("completion")
    cache_read = prices.get("input_cache_read", prompt)
    if not _valid(prompt, completion, cache_read):
        return Charge(kind, None, input_tokens, output_tokens)

    cached = usage.get("cached_tokens") or 0
    usd = (input_tokens - cached) * prompt + cached * cache_read + output_tokens * completion
    return Charge(kind, usd, input_tokens, output_tokens)


def dictation_charge(seconds: float | None) -> Charge:
    """Price of a speech-to-text request: the recording length times the price for each second."""
    if seconds is None:
        return Charge(DICTATION, None)
    per_second = _model_prices(config.TRANSCRIBE_MODEL).get("prompt")
    usd = seconds * per_second if _valid(per_second) else None
    return Charge(DICTATION, usd, seconds=seconds)


# --- Texts for the UI ------------------------------------------------------------------


def format_usd(usd: float | None) -> str:
    return f"${usd:.6f}" if usd is not None else "not available"


def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def _tokens(charge: Charge) -> str:
    return f"{charge.input_tokens:,} input + {charge.output_tokens:,} output tokens"


def answer_caption(charges: list[Charge]) -> str:
    """The price line below an answer: the answer charge, and the output check charge if any."""
    known = all(charge.usd is not None for charge in charges)
    parts = [f"Price: {format_usd(sum(c.usd for c in charges) if known else None)}"]
    if len(charges) == 1:
        if charges[0].input_tokens is not None:
            parts.append(_tokens(charges[0]))
    else:
        for charge in charges:
            tokens = f" ({_tokens(charge)})" if charge.input_tokens is not None else ""
            parts.append(f"{LABELS[charge.kind][0]} {format_usd(charge.usd)}{tokens}")
    return " · ".join(parts)


def total_usd(charges: list[Charge]) -> float:
    """The sum of the known prices."""
    return sum(charge.usd for charge in charges if charge.usd is not None)


def total_lines(charges: list[Charge]) -> list[str]:
    """One line for each kind of request in the interview, and a line for the requests with no price."""
    lines = []
    for kind, (_, label) in LABELS.items():
        group = [charge for charge in charges if charge.kind == kind]
        if not group:
            continue
        if kind == DICTATION:
            seconds = sum(charge.seconds for charge in group if charge.seconds is not None)
            details = f"{_count(len(group), 'recording')}, {_count(round(seconds), 'second')}"
        else:
            details = _count(len(group), "request")
        lines.append(f"{label}: {format_usd(total_usd(group))} ({details})")

    missing = sum(charge.usd is None for charge in charges)
    if missing:
        lines.append(f"No price for {_count(missing, 'request')}.")
    return lines
