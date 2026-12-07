# llm-gateway Specification

## Purpose

Defines how the system talks to the OpenRouter API: API key handling, model and temperature settings, request sending, and error reporting to the user.

## Requirements

### Requirement: OpenRouter as the LLM provider
The system SHALL send all LLM requests to the OpenRouter API. Chat requests SHALL go to the chat-completion API. Speech-to-text requests SHALL go to the transcription API.

#### Scenario: Request goes to OpenRouter
- **WHEN** the system needs an LLM answer
- **THEN** the system sends the request to the OpenRouter API endpoint

### Requirement: API key from configuration
The system SHALL read the OpenRouter API key from the `OPENROUTER_API_KEY` environment variable or a local `.env` file. The key SHALL NOT appear in source code, in the UI, or in logs.

#### Scenario: Key is present
- **GIVEN** `OPENROUTER_API_KEY` is set
- **WHEN** the app starts
- **THEN** the app allows the interview to start

#### Scenario: Key is missing
- **GIVEN** `OPENROUTER_API_KEY` is not set
- **WHEN** the app starts
- **THEN** the app shows an error message that explains how to set the key
- **AND** the app does not allow the interview to start

### Requirement: Model setting
The system SHALL use one OpenRouter model ID, set by `MODEL` in the application configuration, for every interview request. Only a developer SHALL change it, in the configuration file. The UI SHALL NOT show a model control.

#### Scenario: Configured model is sent
- **GIVEN** `MODEL` in the configuration is `openai/gpt-4o-mini`
- **WHEN** the system sends an interview request
- **THEN** the request uses the model ID `openai/gpt-4o-mini`

#### Scenario: No model control in the UI
- **WHEN** the user opens the app
- **THEN** the page shows no control to see or change the model

### Requirement: Temperature setting
The system SHALL use one temperature value, set by `TEMPERATURE` in the application configuration, for every interview request. The value SHALL be from 0.0 to 1.5, and the initial value SHALL be 0.7. Only a developer SHALL change it, in the configuration file. The UI SHALL NOT show a temperature control.

#### Scenario: Configured temperature is sent
- **GIVEN** `TEMPERATURE` in the configuration is 0.7
- **WHEN** the system sends an interview request
- **THEN** the request uses temperature 0.7

#### Scenario: No temperature control in the UI
- **WHEN** the user opens the app
- **THEN** the page shows no control to see or change the temperature

### Requirement: Response limit
The system SHALL limit each chat response to a maximum number of output tokens, to control cost. A speech-to-text request SHALL have no output token limit, because the transcription API does not take one. The recording length limit controls its cost.

#### Scenario: Chat request contains a token limit
- **WHEN** the system sends a chat request
- **THEN** the request contains a maximum output token value

### Requirement: Error handling
The system SHALL show a clear, user-friendly error message in the chat when an OpenRouter request fails (network error, invalid key, rate limit, timeout, or empty answer). The app SHALL NOT crash and SHALL keep the chat history.

The system SHALL wait at most 60 seconds for each attempt. After a timeout, the system SHALL send the request one more time, so the user can wait about 120 seconds in total before the error message.

#### Scenario: Invalid API key
- **GIVEN** the API key is not valid
- **WHEN** the system sends a request
- **THEN** the app shows a message that the API key is not valid
- **AND** the earlier chat messages stay visible

#### Scenario: Timeout
- **GIVEN** OpenRouter does not answer in 60 seconds
- **WHEN** the system waits for an answer
- **THEN** the system sends the request one more time and waits up to 60 seconds again
- **AND** if the second attempt also does not answer, the app stops the wait after about 120 seconds in total and shows a message to try again

### Requirement: Progress indicator
The system SHALL show a progress indicator while it waits for the LLM answer.

#### Scenario: Waiting for the answer
- **WHEN** the system sends a request and the answer has not arrived
- **THEN** the app shows a progress indicator
