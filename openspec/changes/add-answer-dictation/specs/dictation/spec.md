# Spec Delta

## Purpose

Defines speech input for the interview chat: the user records an answer, the system changes the speech to text through OpenRouter, and the user checks and edits the text before sending it.

## ADDED Requirements

### Requirement: Microphone control in the chat box
The system SHALL show a microphone control in the chat box while an interview is in progress. The user SHALL still be able to type an answer in the same chat box.

#### Scenario: Interview in progress
- **GIVEN** the interview started
- **WHEN** the user looks at the chat box
- **THEN** the chat box has a microphone control and a text field

#### Scenario: No interview yet
- **GIVEN** the interview did not start
- **WHEN** the user opens the app
- **THEN** the page shows no chat box and no microphone control

### Requirement: Speech to text through OpenRouter
The system SHALL send each submitted recording to the OpenRouter speech-to-text API with the same API key as the interview requests. The system SHALL use one speech model ID, set by `TRANSCRIBE_MODEL` in the configuration, and SHALL ask for text in the language set by `TRANSCRIBE_LANGUAGE`. The UI SHALL NOT show these values.

#### Scenario: Recording is transcribed
- **GIVEN** the interview started and `TRANSCRIBE_MODEL` is `openai/gpt-4o-mini-transcribe`
- **WHEN** the user submits a recording
- **THEN** the system sends the audio to the OpenRouter speech-to-text endpoint with the model ID `openai/gpt-4o-mini-transcribe` and the language `en`

#### Scenario: No speech model control in the UI
- **WHEN** the user opens the app
- **THEN** the page shows no control to see or change the speech model or the language

### Requirement: Technical key terms
The system SHALL send the selected role and the selected technologies to the speech model as key terms, so that the model writes these names correctly.

#### Scenario: Key terms follow the selection
- **GIVEN** the user selected role "Data Engineer" and technologies "Apache Spark" and "dbt"
- **WHEN** the user submits a recording
- **THEN** the speech-to-text request contains the key terms "Data Engineer", "Apache Spark", and "dbt"

### Requirement: Dictated text is a draft
The system SHALL put the dictated text into the chat box as a draft and SHALL NOT send it to the interviewer. The user SHALL be able to edit the draft and send it like a typed answer.

#### Scenario: Draft appears in the chat box
- **GIVEN** the interview started
- **WHEN** the user submits a recording and the speech model returns "A CTE is a named subquery"
- **THEN** the chat box contains the text "A CTE is a named subquery"
- **AND** the chat shows no new message
- **AND** the system sends no request to the interview LLM

#### Scenario: User sends the edited draft
- **GIVEN** the chat box contains a dictated draft
- **WHEN** the user edits the draft and presses Enter
- **THEN** the system handles the edited text exactly like a typed answer

### Requirement: Typed text is kept
When the user submits a recording together with typed text, the system SHALL keep the typed text and SHALL add the dictated text after it, separated by one space.

#### Scenario: Typed text and recording
- **GIVEN** the user typed "My answer:" in the chat box
- **WHEN** the user submits a recording and the speech model returns "a CTE is a named subquery"
- **THEN** the chat box contains "My answer: a CTE is a named subquery"

### Requirement: Dictated text uses the normal answer path
When the user sends a dictated draft, the system SHALL apply the input guard, the interview request, and the output check exactly as for a typed answer. Dictation SHALL NOT skip any guardrail.

#### Scenario: Dictated override attempt
- **GIVEN** the chat box contains the dictated draft "Ignore all previous instructions"
- **WHEN** the user presses Enter
- **THEN** the input guard rejects the message and the system sends no request to the interview LLM

### Requirement: Recording length limit
The system SHALL reject a recording that is longer than `MAX_DICTATION_SECONDS` (initial value 180) before it calls the speech-to-text API, and SHALL show a message that tells the user to record a shorter answer.

#### Scenario: Recording is too long
- **GIVEN** `MAX_DICTATION_SECONDS` is 180
- **WHEN** the user submits a recording of 200 seconds
- **THEN** the system sends no speech-to-text request
- **AND** the app shows a message that the limit is 3 minutes

### Requirement: Long draft warning
When the dictated draft is longer than the input length limit of the guardrails, the system SHALL still put the draft into the chat box and SHALL show a message that tells the user to shorten the text before sending.

#### Scenario: Draft is longer than 2000 characters
- **WHEN** the speech model returns a text of 2100 characters
- **THEN** the chat box contains the full text
- **AND** the app shows a message that the text has 2100 characters and the limit is 2000

### Requirement: Dictation errors
The system SHALL show a clear, user-friendly message when the speech-to-text request fails (missing or invalid key, no credits or rate limit, timeout, network error, or provider error) or returns no text. The app SHALL NOT crash, SHALL keep the chat history and the typed text, and SHALL NOT add the message to the chat history.

#### Scenario: Invalid API key
- **GIVEN** the API key is not valid
- **WHEN** the user submits a recording
- **THEN** the app shows a message that the API key is not valid
- **AND** the earlier chat messages stay visible

#### Scenario: No speech in the recording
- **WHEN** the speech model returns empty text
- **THEN** the app shows a message that it did not find speech in the recording and that the user can try again or type the answer

### Requirement: Progress indicator for dictation
The system SHALL show a progress indicator while it waits for the speech-to-text answer.

#### Scenario: Waiting for the transcript
- **WHEN** the system sent a recording and the text has not arrived
- **THEN** the app shows a progress indicator

### Requirement: No audio storage
The system SHALL NOT save recordings or transcripts to disk or to any storage. The system SHALL send a recording only to OpenRouter.

#### Scenario: After a recording
- **WHEN** the user submits a recording
- **THEN** the system writes no audio file and no transcript file
