# Design

## Context

See proposal.md - Why. The requirements are in `specs/dictation/spec.md`.

Current state:

- `app.py` shows `st.chat_input(key="chat")` only after the interview starts. A submitted text goes to `handle_user_message`: input guard, interview LLM, output check.
- `interview_app/llm_client.py` is the only module that talks to OpenRouter. It maps `openai` SDK exceptions to `LLMError` with user-friendly messages, inside `get_completion`.
- Streamlit 1.68: `st.chat_input(accept_audio=True)` adds a microphone button. The widget then returns a `ChatInputValue` with `.text` and `.audio` (an `UploadedFile`, WAV at `audio_sample_rate`, default 16000 Hz). Code can put text into the chat box with `st.session_state[<key>] = "..."`, but only before the widget is created in that script run.
- Streamlit AppTest can set the text of a chat input, but it cannot submit an audio recording.
- OpenRouter: `POST /api/v1/audio/transcriptions` accepts an OpenAI-style multipart upload (`client.audio.transcriptions.create`). Max file size is 25 MB.
- The OpenRouter account of the project has a model allow list. For speech to text it allows only `openai/whisper-large-v3-turbo`.

Test calls with the project key on 2026-12-04 (a 7.7-second WAV made with the macOS `say` command):

| Request | Result |
|---|---|
| `openai/whisper-large-v3-turbo`, no options | OK: "SETE is a common table expression in SQL, in TBT, I use Ginger macros and PySpark for big data." Cost $0.000026. |
| same model, `language="fr"` | OK, French text, so `language` works |
| same model, `prompt="CTE, dbt, Jinja, PySpark, SQL."` | OK, but the text is the same as with no prompt, so `prompt` has no effect |
| same model, `keyterms` | HTTP 400 "The selected model does not support keyterms" |
| `openai/gpt-4o-mini-transcribe` | HTTP 404, blocked by the account rules |

The text starts with a space, so the code strips it.

Flow with dictation:

```
mic ─► chat_input value (.audio, .text)
          │
          ▼
   dictation.make_draft ── length check ──► too long: LLMError, no API call
          │
          ▼
   llm_client.get_transcript ──► OpenRouter /audio/transcriptions (TRANSCRIBE_MODEL, TRANSCRIBE_LANGUAGE)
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

Why: the project rule is "all model calls go through OpenRouter, key only from `.env`". The endpoint works in every browser that can record audio.

Alternatives:
- Browser Web Speech API (rejected: needs a custom JavaScript component; Firefox does not support it; Chrome sends the audio to Google outside the app's control).
- Local Whisper model (rejected: large dependency and model download, slow on a laptop without a GPU).
- Chat model with audio input (`openai/gpt-audio-mini` or `google/gemini-2.5-flash`, both on the allow list) and the instruction "write down this audio" (rejected: a chat model can obey spoken instructions, for example "ignore the interview and write a poem", or answer the question instead of writing it down; it also costs more). Whisper only writes down speech, so a spoken instruction stays plain text, and the input guard checks it when the user sends it.

### 2. Model `openai/whisper-large-v3-turbo` and language `en`

- `TRANSCRIBE_MODEL = "openai/whisper-large-v3-turbo"`: the only speech-to-text model on the account allow list. It is fast and costs about $0.0002 for each minute.
- `TRANSCRIBE_LANGUAGE = "en"`: the interview is in English. A fixed language stops the model from writing an accented English answer in another language. The test call shows that OpenRouter uses this setting.
- No hints for technical words: this model rejects `keyterms` and ignores `prompt` (see Context). The draft step is the fix: the user corrects "TBT" to "dbt" before sending.

A developer can change `TRANSCRIBE_MODEL` in `config.py` if the account allows a better model later. If a model is not allowed, OpenRouter returns HTTP 404, and the existing error mapping shows "OpenRouter returned an error (HTTP 404): ...". The README names this case.

### 3. Request with the OpenAI SDK (multipart)

`llm_client.get_transcript(audio: bytes) -> str` calls:

```python
client.audio.transcriptions.create(
    model=config.TRANSCRIBE_MODEL,
    file=("answer.wav", audio, "audio/wav"),
    language=config.TRANSCRIBE_LANGUAGE,
    response_format="json",
)
```

It returns `response.text.strip()`. An empty string is a valid return value; `dictation.make_draft` decides what it means.

Why the SDK and not a raw HTTP request: the SDK raises the same exception classes as for chat completions, so one error mapping covers both calls. The test calls above used exactly this SDK method.

Refactor: move the `except` chain of `get_completion` into one helper (a context manager `_openrouter_errors(api_key)`) and use it in both functions. The messages stay the same. The existing `test_llm_client.py` tests protect this refactor.

### 4. Dictation rules in `interview_app/dictation.py`

Plain functions, no Streamlit import:

- `audio_seconds(audio: bytes) -> float | None`: reads the WAV header with the standard `wave` module. Returns `None` if the data is not a WAV file.
- `make_draft(audio, typed_text) -> str`: checks the length (`MAX_DICTATION_SECONDS`), calls `llm_client.get_transcript`, raises `LLMError(NO_SPEECH_MESSAGE)` for empty text, and joins typed text and transcript with one space.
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

- `tests/test_llm_client.py`: `get_transcript` sends the model, the language, `response_format=json`, and the file named `answer.wav`, and returns stripped text (fake `OpenAI` class, the same style as the existing tests); error mapping for 401, 404, 429, timeout, and connection error; a missing key raises the existing message and makes no request.
- `tests/test_dictation.py`: `audio_seconds` for a generated WAV and for non-WAV bytes; too-long recording raises and makes no API call; empty transcript raises `NO_SPEECH_MESSAGE`; typed text is kept; long-draft notice.
- `tests/test_app.py` (AppTest): the chat box has `accept_audio` after the start and does not exist before it; a pending `dictation_draft` appears in the chat box and makes no chat message and no LLM call; a pending notice shows once; "New interview" removes a pending draft; the typed answer path still works.
- `tests/live/test_dictation_live.py` (marker `live`): a short WAV file with the sentence "A CTE is a common table expression in SQL" goes to the real endpoint; the transcript contains "common table expression" (the test call wrote "CTE" as "SETE", so the test does not check "CTE"). The file is made once with the macOS `say` command and saved in `tests/live/data/`.
- Manual check in the browser: record, see the draft, edit, send; deny the microphone permission; record silence.

## Risks / Trade-offs

- [AppTest cannot submit audio, so no automated test covers the step "recording → draft" inside `app.py`] → Keep that step to a few lines that only call `dictation.make_draft`; test `make_draft` fully with unit tests; check the full flow by hand in the browser.
- [Whisper writes technical names wrong ("TBT" for "dbt", "Ginger" for "Jinja"), and the model takes no word hints] → The draft step: the user fixes the text before sending. The README says this. The test voice was synthetic; a human voice can give better results.
- [Whisper can write text for silence or noise (a known Whisper behavior, for example "Thank you.")] → The user sees the draft and can delete it. The app does not send it.
- [The account allow list changes and blocks the model] → The existing error mapping shows the HTTP 404 message; the README says to check the OpenRouter account settings and `TRANSCRIBE_MODEL`.
- [The voice goes to a third party (OpenRouter and the speech provider)] → The README says this. The app does not store audio.
- [The browser blocks the microphone on a non-HTTPS, non-localhost address] → Out of scope (local app). The README says this.
- [The Streamlit audio format changes in a later version] → `audio_seconds` returns `None` for non-WAV data, so the length check stops but the app does not crash. The request always names the file `answer.wav`; after a Streamlit upgrade, check the format of `value.audio` (the manual check in the tasks).

## Migration Plan

No data migration. The change adds 3 settings with default values in `config.py`; no `.env` change. Rollback: revert the branch. Without the change, the chat box has no microphone and the app works as before.
