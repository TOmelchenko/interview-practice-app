# Design

## Context

See proposal.md for the reason and the scope, and `specs/request-pricing/spec.md` for the required behavior.

Current state:

- `llm_client.get_completion` returns a `ChatResult` with `usage = {prompt_tokens, completion_tokens, total_tokens}`. Nothing in the app reads `usage`. Only the evaluation report uses `total_tokens`.
- The guard model request runs inside `output_guard.check_answer` → `judge.judge_on_role` → `judge._ask_json` → `get_completion`. Its `usage` is lost in `_ask_json`.
- `llm_client.get_transcript` returns only the text. `dictation.make_draft` raises `LLMError` for all failures, also for "no speech" after a successful (charged) request.
- `app.py` keeps the chat as a list of message dicts in `st.session_state.messages`. "New interview" and a change of the selection call `reset_interview`.

Facts from checks on 2026-12-06:

- `GET https://openrouter.ai/api/v1/models` returns 464 models, but no speech-to-text model. With `?output_modalities=all`, it returns 739 models (1.3 MB, 0.4–0.9 s), with `openai/whisper-large-v3-turbo`.
- The `pricing` values are strings in US dollars for each token (for Whisper: for each second of audio). Some models have the value `"-1"` (variable price, for example `openrouter/auto`). 86 models have an `overrides` list (higher prices from 272,000 input tokens).
- A chat reply contains `usage.cost`, `usage.prompt_tokens_details.cached_tokens`, and `usage.cost_details`. A transcription reply contains `usage.seconds` and `usage.cost`. In both test requests, the price that the formula below gives is equal to `usage.cost`.
- The project has no direct HTTP dependency. The `openai` SDK uses `httpx2` internally.

## Goals / Non-Goals

**Goals:**

- Keep the price logic in one module with no Streamlit import, so that unit tests cover it with no network.
- Make no change to the interview, guardrails, and dictation behavior. A failed price list never stops the interview.
- Get the price list at most once in each hour, and not for each answer.

**Non-Goals:**

- Exact agreement with the OpenRouter bill in every case. The OpenRouter activity page stays the source of the exact bill.
- Prices for the evaluation command and the live tests.

## Decisions

### 1. Price list: one request with the standard library

`pricing.py` sends `GET {OPENROUTER_BASE_URL}/models?output_modalities=all` with `urllib.request.urlopen` and a timeout of `PRICES_TIMEOUT_SECONDS` (10). It sends no API key. It keeps, for each model ID, the price values that are strings with a valid number, as floats. It ignores other values (for example the `overrides` list).

Alternatives:

- `OpenAI.models.list()` of the SDK: it needs an API key, and the prices are in the undeclared extra fields of the SDK model objects. This is hard to read.
- `httpx2`: it is only an indirect dependency of the `openai` SDK. A direct import would depend on an SDK internal choice.
- The per-model endpoint `/api/v1/models/{id}/endpoints`: 3 requests in place of 1, and prices for each provider, which the app does not need.

### 2. Cache in module memory, with old-list fallback

`pricing.py` keeps the list and the time of the last attempt in a module variable. `get_prices()` returns the list in memory when it is newer than `PRICE_CACHE_SECONDS` (3600). When a refresh fails, it logs a warning, keeps the old list (or `None` if there is no list), and does not try again for `PRICE_RETRY_SECONDS` (60). The list is the same for all users, so all browser sessions of one Streamlit server use one list.

Alternatives:

- `st.cache_data(ttl=3600)`: it puts a Streamlit import into the price module, and it cannot keep the old list when a refresh fails.
- A new request for each answer: 1.3 MB and up to 0.9 s more for each answer.
- No retry delay: when the endpoint does not answer, each answer waits up to 10 s more.

### 3. Price formula

For a chat request (interview or guard model):

```
price = (prompt_tokens - cached_tokens) × prompt
      + cached_tokens × input_cache_read      (prompt price when the list has no input_cache_read)
      + completion_tokens × completion
```

For a dictation request: `price = seconds × prompt` (the Whisper `completion` price is 0).

The price is not available (`None`) when the list is `None`, the model is not in the list, `prompt` or `completion` is missing, a needed price is negative, or the token counts are missing.

Cached tokens are important for this app. OpenAI caches a prompt of 1,024 tokens or more with no request option, and the interview history becomes longer than that after a few answers. A cached token costs half of the input price for `gpt-4o-mini`. A formula without cached tokens shows a price that is too high.

Other price parts (`request`, `input_cache_write`, `internal_reasoning`, `overrides`, and more) are out of scope. `MODEL`, `GUARD_MODEL`, and `TRANSCRIBE_MODEL` do not use them.

### 4. Calculated price, not the OpenRouter cost

The app shows the price from decision 3. It does not show `usage.cost` from the reply.

- The feature asks for a calculation from the models endpoint prices.
- The calculation shows the parts of the price (input and output tokens), and the user can see why a long history costs more.

`get_completion` adds `cached_tokens` and `cost` (the OpenRouter `usage.cost`, `None` when the reply has none) to the `usage` dict. Only the live test reads `cost`, to check the formula against the real charge.

Alternative: show `usage.cost`. It is exact and simpler, but it calculates nothing and does not use the price list.

### 5. Dictation length from the WAV header

`app.py` gets the length of the recording with the existing `dictation.audio_seconds(audio)`. For the test recording, it gives 3.493375 seconds. OpenRouter reports 3.493 seconds. `get_transcript` does not change. For data that is not WAV, the length is `None` and the price is not available. Streamlit 1.68 always sends WAV (see the archived change `add-answer-dictation`, task 5.3).

Alternative: return `usage.seconds` from `get_transcript`. It changes the return type of a function that `dictation.py` and its tests use, for the same value.

### 6. "No speech" is a separate error type

`dictation.py` adds `class NoSpeechError(LLMError)` and raises it in place of `LLMError(NO_SPEECH_MESSAGE)`. `app.py` adds a dictation price when `make_draft` returns a draft or raises `NoSpeechError`. For other errors (too long, no key, HTTP errors), it adds no price. The existing code and tests that catch `LLMError` do not change, because `NoSpeechError` is a subclass.

### 7. Guard model usage goes back through the return values

- `judge._ask_json` returns `(data, usage)`. The 2 evaluation judges ignore `usage`.
- `judge.judge_on_role` adds `"usage"` to its result dict.
- `output_guard.OutputCheck` gets the field `guard_usage: dict` (empty when no guard request ran or the guard request failed).
- `app.ask_llm` returns `(text, charges)`: the answer charge, and the output check charge when `guard_usage` is not empty.

Alternative: a global usage collector that `get_completion` writes to. It hides the data flow, and parallel Streamlit sessions would share it.

### 8. Charges in the session state

`pricing.Charge` is a frozen dataclass: `kind` (`"answer"`, `"output check"`, or `"dictation"`), `usd` (`float | None`), `input_tokens`, `output_tokens`, `seconds`.

- Each assistant message dict gets the key `charges` (a list, empty for warnings and errors). The message comment in `app.py` lists the new key.
- `st.session_state.charges` holds all charges of the current interview, also the dictation charges, which belong to no message. `reset_interview` clears it.
- `pricing.answer_caption(charges)` and `pricing.total_lines(charges)` make the texts. They are pure functions, so unit tests check the exact texts of the spec.

### 9. UI elements

- Price line: `st.caption(...)` inside the same `st.chat_message` as the answer, below the text. `render()` adds it when `msg["charges"]` is not empty.
- Sidebar, below "New interview", only when `st.session_state.charges` is not empty: `st.divider()`, `st.metric("Interview price", ...)` with a help text ("Calculated from the OpenRouter price list, in US dollars"), and `st.caption` with the lines from `total_lines`.

### 10. Format with 6 decimal places

`f"${usd:.6f}"`. The smallest realistic charge is a 1-second recording ($0.0000033 → "$0.000003"). An answer costs about $0.0003, and a long interview less than $0.01. A fixed number of decimal places makes the values easy to compare. Cents ("$0.00") show nothing useful. Significant digits give values of different lengths.

### 11. Settings

In `config.py`, a new section "Price list":

- `PRICES_URL = f"{OPENROUTER_BASE_URL}/models?output_modalities=all"`
- `PRICE_CACHE_SECONDS = 3600`
- `PRICE_RETRY_SECONDS = 60`
- `PRICES_TIMEOUT_SECONDS = 10`

## Risks / Trade-offs

- [The first answer after the app start, and the first answer in each hour, waits for the price list (0.4–0.9 s)] → The request runs inside the existing spinner. It runs at most once in each hour.
- [The models endpoint does not answer] → Timeout of 10 s, then no new attempt for 60 s. The app shows "not available" and the token counts. The interview continues.
- [The model price in the list can be different from the price of the provider that OpenRouter selects] → For `gpt-4o-mini`, both providers have the same price. The live test compares the calculated price with `usage.cost`.
- [A developer changes `MODEL` to a model with other price parts] → The live test shows the difference. The README says which price parts the app uses.
- [Some charged requests that fail are not counted (an empty model answer, a guard reply that is not valid JSON)] → They are rare. The README says that the OpenRouter activity page shows the exact bill.
- [2 sessions get the price list at the same time] → 2 requests in place of 1. No other effect.
- [Offline tests call the real endpoint by mistake] → The `pricing` tests replace `urlopen`. An autouse fixture in `tests/test_app.py` replaces the price list with fixed prices.

## Migration Plan

No data migration. To roll back, revert the commits of this change. The app then works as before, with no price display.
