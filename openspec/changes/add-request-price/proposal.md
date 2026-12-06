# Proposal

## Why

Each LLM request costs OpenRouter credits, but the user cannot see how much. The user sees only the answer, not its price or its token counts. A price line for each answer and a total for the interview show the cost of the practice and make the effect of long answers and long histories visible. OpenRouter publishes current model prices at its models endpoint, so the app can calculate the price of each request from the token counts that it already gets.

## What Changes

- Get the current model prices from the OpenRouter models endpoint (`GET /api/v1/models?output_modalities=all`). The `output_modalities=all` filter is necessary: without it, the list does not contain the speech-to-text model. The app keeps the price list in memory for 1 hour, so it does not send this request for each answer. The request needs no API key and costs no credits.
- Calculate the price of each request that the app sends:
  - the interview model request (the answer): input tokens, cached input tokens, and output tokens, multiplied by the prices of `MODEL`,
  - the guard model request (the output check, only when `OUTPUT_CHECK_MODE = "full"`): the same calculation with the prices of `GUARD_MODEL`,
  - the dictation request (speech to text): the recording length in seconds, multiplied by the price for each second of `TRANSCRIBE_MODEL`.
- Show a small gray line below each interviewer answer with the price of the answer and its input and output token counts. When the output check used the guard model, the line also shows the price of that check.
- Show the price of the current interview in the sidebar: the total, and the parts for answers, output checks, and dictation. "New interview" and a change of the role, technologies, or level set the total to zero, together with the chat.
- When the app cannot get the price list, or the list has no valid price for a model, the app shows "not available" for the price and still shows the token counts. The interview continues as before.
- Keep more token data from each request: the cached input tokens, and the cost that OpenRouter reports in its reply. The app does not show the OpenRouter cost. A live test uses it to check the calculation.
- Add developer settings in `config.py` for the price list address and the cache times. The UI does not show them.
- Add a "Price" section to the README.

## Capabilities

### New Capabilities

- `request-pricing`: The price list from OpenRouter, the price calculation for the interview, guard, and dictation requests, the price line below each answer, the interview total in the sidebar, and the behavior when no price is available.

### Modified Capabilities

<!-- None. The interview, guardrails, and dictation behavior does not change. The price line does not show the model ID, so the llm-gateway rule "no control to see or change the model" stays true. -->

## Impact

- Code: new module `interview_app/pricing.py` (price list, cache, calculation, price text; no Streamlit import), `interview_app/config.py` (price list settings), `interview_app/llm_client.py` (cached tokens and OpenRouter cost in the usage data), `interview_app/judge.py` and `interview_app/output_guard.py` (the guard model usage goes back to the caller), `interview_app/dictation.py` (a separate error type for "no speech", because OpenRouter charges that request), `app.py` (price line, sidebar total, prices in the session state).
- Tests: unit tests for `pricing.py` with no network, updated tests for the client, the judge, the output check, and dictation, AppTest tests for the price line and the sidebar total, and 1 live test file (marker `live`).
- Dependencies: none new. The app gets the price list with the Python standard library (`urllib.request`).
- External system: OpenRouter models endpoint. The response is about 1.3 MB (739 models, checked on 2026-12-06). Prices on 2026-12-06: `openai/gpt-4o-mini` $0.00000015 for each input token, $0.0000006 for each output token, $0.000000075 for each cached input token; `openai/whisper-large-v3-turbo` $0.00000333 for each second of audio.
- Accuracy, checked on 2026-12-06: for a chat request of 10 input and 2 output tokens, the calculation ($0.0000027) is equal to the OpenRouter cost in the reply. For a recording of 3.493 seconds, the calculation ($0.00001163) is equal to the OpenRouter cost in the reply.

## Out of Scope

- A price estimate before the user sends a message. It needs a tokenizer and a guess of the answer length.
- Price parts that the app models do not use: the price for each request, cache write, internal reasoning, images, web search, and the higher price levels for very long prompts (`overrides`, from 272,000 input tokens). For a model with such prices, the app price can be lower than the real cost.
- Prices of requests that fail. OpenRouter usually does not charge them. Rare cases with a charge (for example an empty model answer, or a guard reply that is not valid JSON) are not in the price.
- The price of the evaluation command and the live tests. The evaluation report keeps its token column.
- A cost limit or a warning when the interview becomes expensive.
- Prices in other currencies than US dollars.
- A total for more than one interview, and storage of prices after the browser session ends.
- The display of the OpenRouter cost from the reply in place of the calculated price.
