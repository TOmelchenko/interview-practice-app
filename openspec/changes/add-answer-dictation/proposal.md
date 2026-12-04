# Proposal

## Why

In a real interview, the candidate speaks the answer. Typing a long technical answer is slow and does not train the spoken answer. A dictation mode lets the user speak the answer, read the text, fix it, and send it. The first version listed voice input as out of scope. Streamlit 1.68 now has a microphone button in `st.chat_input`, and OpenRouter now has a speech-to-text endpoint, so the app can add dictation with no new dependency and the same API key.

## What Changes

- Add a microphone button to the chat box (`st.chat_input(accept_audio=True)`). The typed answer path stays the same.
- When the user submits a recording, the app sends the audio to the OpenRouter speech-to-text endpoint (`/api/v1/audio/transcriptions`) and gets the text back.
- The app puts the text into the chat box. The app does NOT send it. The user reads the text, fixes wrong words, and presses Enter. If the user typed text before the recording, the app keeps that text and adds the dictated text after it.
- The sent text goes through the same path as a typed answer: input guard, interview LLM, and output check.
- The app sends the selected role and technologies to the speech model as key terms, so that it writes names like "PySpark", "dbt", or "DAX" correctly. The app asks for English text.
- The app rejects a recording that is longer than a configured limit (initial value 3 minutes) before it calls the API, to control cost and to stay near the 2000-character input limit.
- The app shows a clear message when the transcription fails (no key, invalid key, no credits, timeout, network error, or no speech found). The chat history stays, and the user can type the answer.
- Add developer settings in `config.py`: `TRANSCRIBE_MODEL` (initial value `openai/gpt-4o-mini-transcribe`), `TRANSCRIBE_LANGUAGE` (`en`), and `MAX_DICTATION_SECONDS` (180). The UI does not show them.
- Update the chat box placeholder and the README to explain dictation and that the voice goes to OpenRouter.

## Capabilities

### New Capabilities

- `dictation`: Speech input for the chat box: the microphone control, the speech-to-text call to OpenRouter, the draft text that the user edits before sending, the recording limit, and the error messages for dictation.

### Modified Capabilities

<!-- None. The sent text uses the existing interview-session and guardrails behavior without change. The llm-gateway requirements cover chat-completion requests and stay as they are. -->

## Impact

- Code: `app.py` (chat box with audio, draft text in session state, dictation notice), new module `interview_app/dictation.py` (audio length check, key terms, speech-to-text request, error mapping), `interview_app/config.py` (3 new settings).
- Tests: unit tests for `dictation.py` with a mocked HTTP client, AppTest tests for the draft text in the chat box, and 1 live test (marker `live`) with a short WAV file.
- Dependencies: none new. The `openai` SDK (already used) sends the request to OpenRouter.
- External system: OpenRouter speech-to-text endpoint. Each recording costs tokens on the user's OpenRouter account (less than 1 cent for each minute of audio with `openai/gpt-4o-mini-transcribe`; the live test checks the real cost in the `usage.cost` field). OpenRouter sends the audio to the speech model provider. The app does not store the audio.
- Browser: the browser asks the user for microphone permission the first time. The microphone works on `http://localhost` and on HTTPS pages.

## Out of Scope

- Automatic send of the dictated text without a user check.
- Live text while the user speaks (streaming transcription).
- Spoken questions from the interviewer (text-to-speech).
- Dictation in languages other than English, and a UI control for the language or the speech model.
- Storage of audio or transcripts after the browser session ends.
- The browser Web Speech API and local speech models (for example, a local Whisper).
- Deployment on a public HTTPS host.
