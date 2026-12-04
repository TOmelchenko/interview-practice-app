# Tasks

## 1. Configuration

- [ ] 1.1 Add a "Dictation" section to `interview_app/config.py` with `TRANSCRIBE_MODEL = "openai/gpt-4o-mini-transcribe"`, `TRANSCRIBE_LANGUAGE = "en"`, and `MAX_DICTATION_SECONDS = 180`, each with a short comment; verify the model ID is listed by `https://openrouter.ai/api/v1/models?output_modalities=transcription`
- [ ] 1.2 Extend `tests/test_config.py`: `TRANSCRIBE_MODEL` is a non-empty `provider/name` ID, `TRANSCRIBE_LANGUAGE` is `None` or a 2-letter code, `MAX_DICTATION_SECONDS` is a positive number; verify `uv run pytest tests/test_config.py` passes

## 2. Speech-to-text request in the OpenRouter client

- [ ] 2.1 Move the `except` chain of `get_completion` in `interview_app/llm_client.py` into one helper (context manager) with the same messages; verify `uv run pytest tests/test_llm_client.py` passes with no test change
- [ ] 2.2 Add `get_transcript(audio: bytes, keyterms: list[str]) -> str` that calls `client.audio.transcriptions.create` with `TRANSCRIBE_MODEL`, file `answer.wav`, `response_format="json"`, `language` only when `TRANSCRIBE_LANGUAGE` is set, and `keyterms` only when the list is not empty; it uses the same client setup and error helper, raises `MISSING_KEY_MESSAGE` without a key, and returns the stripped text (empty string allowed)
- [ ] 2.3 Write tests in `tests/test_llm_client.py`: the real SDK with a fake HTTP transport records the request to `/audio/transcriptions` with the model, the language, `response_format=json`, the file, and one `keyterms[]` part for each term; no `keyterms[]` part for an empty list; no `language` part when it is `None`; 401, 402, 429, timeout, and connection errors give the existing friendly messages and never show the key; a missing key raises `MISSING_KEY_MESSAGE` with no request; verify `uv run pytest tests/test_llm_client.py` passes

## 3. Dictation rules

- [ ] 3.1 Create `interview_app/dictation.py` (no Streamlit import) with `NO_SPEECH_MESSAGE`, `TOO_LONG_MESSAGE`, `audio_seconds(audio)` (WAV header with the `wave` module, `None` for other data), `keyterms(role, technologies)`, `make_draft(audio, typed_text, role, technologies)`, and `long_draft_notice(text)` as described in design.md decision 4
- [ ] 3.2 Write `tests/test_dictation.py` with WAV bytes made in the test by the `wave` module and a mocked `llm_client.get_transcript`: `audio_seconds` gives the right length and `None` for non-WAV bytes; a recording longer than `MAX_DICTATION_SECONDS` raises `LLMError` with the limit in minutes and makes no transcript call; an empty or whitespace transcript raises `NO_SPEECH_MESSAGE`; typed text "My answer:" plus transcript gives "My answer: …" with one space; empty typed text gives the transcript only; key terms are the role and the technologies in order; `long_draft_notice` is `None` at 2000 characters and names 2100 and 2000 at 2100 characters; an `LLMError` from the client passes through unchanged; verify `uv run pytest tests/test_dictation.py` passes

## 4. Chat box with dictation in the UI

- [ ] 4.1 In `app.py`: create the chat box with `accept_audio=True` and the placeholder "Type or dictate your answer, or ask about a data topic"; before the chat box, move `st.session_state.dictation_draft` into `st.session_state.chat` and show `dictation_notice` once with `st.warning`; when the value has audio, call `dictation.make_draft` inside the spinner "The app changes your speech to text...", store the draft or the error notice (the draft then keeps the typed text), and rerun; when the value has no audio, send `value.text` to `handle_user_message` as before; `reset_interview` removes a pending draft and notice
- [ ] 4.2 Extend `tests/test_app.py` (AppTest): no chat box before the start; after the start the chat box has `accept_audio`; a pending `dictation_draft` appears as the chat box value, adds no chat message, and makes no LLM call; a pending notice shows once and is gone on the next run; "New interview" removes a pending draft; the existing typed-answer tests pass without change; verify `uv run pytest` passes (all offline tests)
- [ ] 4.3 Add a "Dictation" section to `README.md`: how to use the microphone button (record, check the draft, edit, press Enter), the browser microphone permission (works on `localhost` and HTTPS), that the voice goes to OpenRouter and the speech provider and the app does not store it, the cost note, the 3-minute limit, and the 3 settings in `config.py` (including `TRANSCRIBE_LANGUAGE = None` if a model rejects `language`); verify the README steps match the app

## 5. Live and manual checks

- [ ] 5.1 Make `tests/live/data/cte_answer.wav` (16 kHz, mono, 16-bit) with `say -o` and `afconvert -f WAVE -d LEI16@16000 -c 1` from the sentence "A CTE is a common table expression in SQL"; verify `audio_seconds` reads its length and the file is smaller than 300 KB
- [ ] 5.2 Write `tests/live/test_dictation_live.py` (marker `live`, skipped without a key): `get_transcript` with the WAV file and key terms `["Data Engineer", "SQL"]` returns text that contains "CTE" or "common table expression" (case-insensitive); verify `uv run pytest -m live tests/live/test_dictation_live.py` passes, and if OpenRouter rejects `language`, set `TRANSCRIBE_LANGUAGE = None`, update the README, and run it again
- [ ] 5.3 Manual check in the browser with `uv run streamlit run app.py`: record a short answer and see the draft in the chat box with no new chat message; edit and send it and get feedback; type text, then record, and see both texts; deny the microphone permission and see that typing still works; record silence and see the "no speech" notice; record the "Ignore all previous instructions" sentence, send it, and see the input guard warning; note in this task the audio MIME type and file name that Streamlit sends

## Workflow follow-up

- Commit after each completed task group.
- After review, merge `feature/dictation-mode` into `main`.
- Archive the change and sync the `dictation` spec to the main specs.
