# Design

## Context

See proposal.md - Why. The requirements are in `specs/dictation/spec.md`.

Current state:

- `app.py` shows `st.chat_input(key="chat")` only after the interview starts. A submitted text goes to `handle_user_message`: input guard, interview LLM, output check.
- `interview_app/llm_client.py` is the only module that talks to OpenRouter. It maps `openai` SDK exceptions to `LLMError` with user-friendly messages, inside `get_completion`.
- Streamlit 1.68: `st.chat_input(accept_audio=True)` adds a microphone button. The widget then returns a `ChatInputValue` with `.text` and `.audio` (an `UploadedFile`, WAV at `audio_sample_rate`, default 16000 Hz). Code can put text into the chat box with `st.session_state[<key>] = "..."`, but only before the widget is created in that script run.
- OpenRouter: `POST /api/v1/audio/transcriptions` accepts an OpenAI-style multipart upload. Max file size is 25 MB. `openai/gpt-4o-mini-transcribe` supports `response_format=json` and `keyterms` (up to 1000 items). The docs list `language` (ISO-639-1) and `prompt` as general parameters.
- Streamlit AppTest can set the text of a chat input, but it cannot submit an audio recording.

Flow with dictation:

```
mic ─► chat_input value (.audio, .text)
          │
          ▼
   dictation.make_draft ── length check ──► too long: LLMError, no API call
          │
          ▼
   llm_client.get_transcript ──► OpenRouter /audio/transcriptions (TRANSCRIBE_MODEL, language, keyterms)
          │
          ▼
   typed text + " " + transcript ──► session_state.dictation_draft ──► rerun ──► chat box (draft)
                                                                                    │ user edits, Enter
                                                                                    ▼
                                                                handle_user_message (guard ► LLM ► output check)
```

## Goals / Non-Goals

**Goals:**
- Keep the speech-to-text call in `llm_client.py` and the dictation rules in a new Streamlit-free module, so that pytest can test them without a browser.
- Reuse the existing OpenRouter client setup and error messages. Add no new dependency.
- Keep the typed answer path unchanged, so that all existing tests pass.

**Non-Goals:**
- Audio processing in Python (no format conversion, no silence trimming, no noise filter).
- A retry button for a failed recording. The user records again.
- A cost display for each recording.

## Decisions

### 1. Speech-to-text through OpenRouter, not in the browser

The app sends the recording to the OpenRouter speech-to-text endpoint with the existing API key.

Why: the project rule is "all model calls go through OpenRouter, key only from `.env`". The endpoint works in every browser that can record audio, and the model gets the technical key terms.

Alternatives:
- Browser Web Speech API (rejected: needs a custom JavaScript component; Firefox does not support it; Chrome sends the audio to Google outside the app's control; no key terms).
- Local Whisper model (rejected: large dependency and model download, slow on a laptop without a GPU).
- Chat-completion model with an `input_audio` part (rejected: OpenRouter recommends the dedicated endpoint for plain transcription; a chat model can answer the question instead of writing it down).

### 2. Model `openai/gpt-4o-mini-transcribe`, language `en`, key terms from the selection

- `TRANSCRIBE_MODEL = "openai/gpt-4o-mini-transcribe"`: low cost, good accuracy, supports `keyterms`. Same provider family as the interview model.
- `TRANSCRIBE_LANGUAGE = "en"`: the interview is in English. A fixed language stops the model from writing an accented English answer in another language.
- Key terms: the selected role and technologies (for example `["Data Engineer", "Apache Spark", "dbt"]`). They help with names that sound like normal words ("dbt", "DAX", "Looker"). A fixed list of extra terms per technology is not part of this change.

Alternatives: `openai/whisper-large-v3-turbo` (cheaper, but no `keyterms` on OpenRouter); `openai/gpt-transcribe` (higher accuracy, higher cost). A developer can change `TRANSCRIBE_MODEL` in `config.py`. If a model does not support `keyterms`, OpenRouter can reject the request, so the code sends `keyterms` only when the list is not empty, and the README names the setting.

### 3. Request with the OpenAI SDK (multipart)

`llm_client.get_transcript(audio: bytes, keyterms: list[str]) -> str` calls:

```python
client.audio.transcriptions.create(
    model=config.TRANSCRIBE_MODEL,
    file=("answer.wav", audio, "audio/wav"),
    language=config.TRANSCRIBE_LANGUAGE,
    response_format="json",
    extra_body={"keyterms": keyterms},
)
```

The SDK encodes a list in a multipart body as repeated `keyterms[]` parts, and this is the format that OpenRouter expects. A unit test with a fake HTTP transport checks the sent form fields.

Why the SDK and not a raw JSON request: the SDK raises the same exception classes as for chat completions, so one error mapping covers both calls.

Refactor: move the `except` chain of `get_completion` into one helper (a context manager `_openrouter_errors(api_key)`) and use it in both functions. The messages stay the same. The existing `test_llm_client.py` tests protect this refactor.

### 4. Dictation rules in `interview_app/dictation.py`

Plain functions, no Streamlit import:

- `audio_seconds(audio: bytes) -> float | None`: reads the WAV header with the standard `wave` module. Returns `None` if the data is not a WAV file.
- `keyterms(role, technologies) -> list[str]`.
- `make_draft(audio, typed_text, role, technologies) -> str`: checks the length (`MAX_DICTATION_SECONDS`), calls `llm_client.get_transcript`, raises `LLMError(NO_SPEECH_MESSAGE)` for empty text, and joins typed text and transcript with one space.
- `long_draft_notice(text) -> str | None`: the message for a draft longer than `MAX_INPUT_CHARS`.

All failures are `LLMError`, so `app.py` needs one `except`.

If `audio_seconds` returns `None` (not WAV), the app skips the length check and the 25 MB API limit applies. Streamlit sends WAV, so this is a fallback only.

Why 180 seconds: the input guard rejects more than 2000 characters. Normal speech is about 130–150 words per minute, about 800–900 characters per minute. So 3 minutes of speech can be longer than 2000 characters, but the user can then shorten the draft. A lower limit stops a long answer before the user sees it. A 3-minute WAV at 16 kHz is about 5.8 MB, below the 25 MB limit.

### 5. Draft handover across a rerun

A Streamlit script cannot change a widget value after it creates the widget in the same run. So:

1. Run N: `st.chat_input` returns a value with `.audio`. `app.py` calls `dictation.make_draft` inside a spinner, puts the result in `st.session_state.dictation_draft` (and a notice in `st.session_state.dictation_notice` if the draft is long or the call failed), then calls `st.rerun()`.
2. Run N+1: before `st.chat_input`, `app.py` moves `dictation_draft` into `st.session_state.chat`. Streamlit shows it in the chat box. `app.py` shows `dictation_notice` once with `st.warning` and removes it.

On a failure, the draft is the typed text (if any), so the user does not lose it. The notice is not a chat message, so it is not sent to the LLM and not kept in the history. `reset_interview` also removes a pending draft and notice.

If the value has no audio, the code path is the same as now: `value.text` goes to `handle_user_message`.

Alternative: send the transcript at once (rejected by the user: a wrong technical word would reach the interviewer).

### 6. Tests

- `tests/test_llm_client.py`: `get_transcript` sends the model, the language, `response_format=json`, the file, and one `keyterms[]` part for each term (real SDK with a fake HTTP transport, so no network); error mapping for 401, 402/429, timeout, and connection error; a missing key raises the existing message.
- `tests/test_dictation.py`: `audio_seconds` for a generated WAV and for non-WAV bytes; too-long recording raises and makes no API call; empty transcript raises `NO_SPEECH_MESSAGE`; typed text is kept; key terms follow the selection; long-draft notice.
- `tests/test_app.py` (AppTest): the chat box has `accept_audio` after the start and does not exist before it; a pending `dictation_draft` appears in the chat box and makes no chat message and no LLM call; a pending notice shows once; "New interview" removes a pending draft; the typed answer path still works.
- `tests/live/test_dictation_live.py` (marker `live`): a short WAV file with the sentence "A CTE is a common table expression in SQL" goes to the real endpoint; the transcript contains "CTE" or "common table expression". The file is made once with the macOS `say` command and saved in `tests/live/data/`.
- Manual check in the browser: record, see the draft, edit, send; deny the microphone permission; record silence.

## Risks / Trade-offs

- [AppTest cannot submit audio, so no automated test covers the step "recording → draft" inside `app.py`] → Keep that step to a few lines that only call `dictation.make_draft`; test `make_draft` fully with unit tests; check the full flow by hand in the browser.
- [OpenRouter can reject `language` for a model, because the model page lists only `response_format` and `keyterms`] → The live test runs with the real model. If OpenRouter rejects it, set `TRANSCRIBE_LANGUAGE = None` and send `language` only when it is set.
- [The SDK sends `keyterms` in a format that OpenRouter does not read] → The unit test checks the multipart parts; the live test checks that the request succeeds. A wrong format lowers accuracy only; it does not break dictation.
- [Speech model errors in technical words] → Key terms, plus the draft step: the user fixes the text before sending.
- [The voice goes to a third party (OpenRouter and the speech provider)] → The README says this. The app does not store audio.
- [The browser blocks the microphone on a non-HTTPS, non-localhost address] → Out of scope (local app). The README says this.
- [The Streamlit audio format changes in a later version] → `audio_seconds` returns `None` for non-WAV data, so the length check stops but the app does not crash. The request always names the file `answer.wav`; after a Streamlit upgrade, check the format of `value.audio` (the manual check in the tasks).

## Migration Plan

No data migration. The change adds 3 settings with default values in `config.py`; no `.env` change. Rollback: revert the branch. Without the change, the chat box has no microphone and the app works as before.
