# request-pricing Specification

## Purpose

Shows the user the price of the OpenRouter requests of the interview: a price line below each interviewer answer and the total of the current interview, calculated from the current OpenRouter model prices.

## Requirements

### Requirement: Price list from OpenRouter
The system SHALL get the model prices from the OpenRouter models endpoint. The request SHALL include the speech-to-text models, so that the list has a price for `TRANSCRIBE_MODEL`. The request SHALL NOT need the API key.

#### Scenario: First price after the app starts
- **GIVEN** the app has no price list
- **WHEN** the system needs the price of a request
- **THEN** the system gets the price list from the OpenRouter models endpoint
- **AND** the list contains prices for `MODEL`, `GUARD_MODEL`, and `TRANSCRIBE_MODEL`

### Requirement: Price list refresh
The system SHALL keep the price list in memory for `PRICE_CACHE_SECONDS` (initial value 3600) and SHALL NOT get it again in that time. When a refresh fails, the system SHALL keep the old list and SHALL try again after `PRICE_RETRY_SECONDS` (initial value 60).

#### Scenario: Second answer in the same hour
- **GIVEN** the system got the price list 10 minutes ago
- **WHEN** the system needs the price of a new answer
- **THEN** the system uses the list in memory and sends no request to the models endpoint

#### Scenario: List is older than one hour
- **GIVEN** the system got the price list 61 minutes ago
- **WHEN** the system needs the price of a new answer
- **THEN** the system gets the price list again

#### Scenario: Refresh fails
- **GIVEN** the system has a price list that is older than one hour
- **WHEN** the refresh fails
- **THEN** the system calculates the price with the old list
- **AND** the system sends no new refresh request in the next 60 seconds

### Requirement: Price of a chat request
The system SHALL calculate the price of an interview or guard model request from the token counts in the OpenRouter reply and the prices of the model that the request used: input tokens that are not cached at the input price, cached input tokens at the cached input price, and output tokens at the output price. When the list has no cached input price, the system SHALL use the input price for cached tokens.

#### Scenario: Request with no cached tokens
- **GIVEN** the price of `openai/gpt-4o-mini` is $0.00000015 for each input token and $0.0000006 for each output token
- **WHEN** an interview request uses 1,000 input tokens and 200 output tokens
- **THEN** the price of the request is $0.000270

#### Scenario: Request with cached tokens
- **GIVEN** the price of `openai/gpt-4o-mini` is $0.00000015 for each input token, $0.000000075 for each cached input token, and $0.0000006 for each output token
- **WHEN** an interview request uses 2,000 input tokens, of which 1,000 are cached, and 200 output tokens
- **THEN** the price of the request is $0.000345

### Requirement: Price of a dictation request
The system SHALL calculate the price of a speech-to-text request as the length of the recording in seconds multiplied by the price for each second of `TRANSCRIBE_MODEL`. A request that returns no speech SHALL also have a price, because OpenRouter charges it.

#### Scenario: Recording of 30 seconds
- **GIVEN** the price of `openai/whisper-large-v3-turbo` is $0.00000333 for each second
- **WHEN** the user submits a recording of 30 seconds
- **THEN** the price of the dictation request is $0.000100

#### Scenario: Recording with no speech
- **WHEN** the user submits a recording of 5 seconds and the speech model returns no text
- **THEN** the dictation request has a price for 5 seconds

### Requirement: Price line below each answer
The system SHALL show a small line below each interviewer answer from the interview model, with the price of the answer and its input and output token counts. The line SHALL NOT show the model ID. Messages that do not come from the interview model (input guard warnings and error messages) SHALL NOT have a price line.

#### Scenario: Answer with the leak-only output check
- **GIVEN** `OUTPUT_CHECK_MODE` is `leak_only`
- **WHEN** the interview model answers with 1,000 input tokens and 200 output tokens at the prices of the scenario "Request with no cached tokens"
- **THEN** the line below the answer is "Price: $0.000270 · 1,000 input + 200 output tokens"

#### Scenario: First question
- **WHEN** the user starts the interview and the interview model asks the first question
- **THEN** the first question has a price line

#### Scenario: Answer replaced by the safe message
- **GIVEN** the output check blocks the answer
- **WHEN** the app shows the safe message in place of the answer
- **THEN** the safe message has a price line with the price of the blocked answer

#### Scenario: Input guard warning
- **WHEN** the input guard rejects a message and the app shows a warning
- **THEN** the warning has no price line

### Requirement: Output check price in the answer line
When the output check used the guard model, the price line of the answer SHALL show the total price of the answer and the guard model request, and the price and token counts of each of them.

#### Scenario: Answer with the full output check
- **GIVEN** `OUTPUT_CHECK_MODE` is `full`
- **WHEN** the interview model answers with 1,000 input and 200 output tokens, and the guard model uses 400 input and 20 output tokens, at the prices of the scenario "Request with no cached tokens"
- **THEN** the line below the answer is "Price: $0.000342 · answer $0.000270 (1,000 input + 200 output tokens) · output check $0.000072 (400 input + 20 output tokens)"

### Requirement: Interview price in the sidebar
After the first request of the interview, the system SHALL show the price of the current interview in the sidebar: the total of all its requests (answers, output checks, and dictation), and one line for each kind of request that occurred, with its price and number of requests.

#### Scenario: Interview with dictation
- **GIVEN** the interview has 2 answers at $0.000270 each and 1 recording of 30 seconds at $0.000100
- **WHEN** the user looks at the sidebar
- **THEN** the sidebar shows the interview price $0.000640
- **AND** the sidebar shows "Answers: $0.000540 (2 requests)" and "Dictation: $0.000100 (1 recording, 30 seconds)"
- **AND** the sidebar shows no line for output checks

#### Scenario: No request yet
- **GIVEN** the interview did not start
- **WHEN** the user opens the app
- **THEN** the sidebar shows no interview price

### Requirement: Interview price reset
The system SHALL set the interview price to zero when it clears the chat history: on "New interview" and on a change of the role, technologies, or level.

#### Scenario: User starts a new interview
- **GIVEN** the sidebar shows an interview price
- **WHEN** the user presses "New interview"
- **THEN** the sidebar shows no interview price

### Requirement: Price not available
When the system cannot get the price list, or the list has no valid price for the model of a request, the system SHALL show "not available" in place of that price, SHALL still show the token counts, and SHALL continue the interview. The interview total SHALL contain only the known prices and SHALL show the number of requests that have no price.

#### Scenario: Models endpoint does not answer
- **GIVEN** the app has no price list and the OpenRouter models endpoint does not answer
- **WHEN** the interview model answers with 1,000 input tokens and 200 output tokens
- **THEN** the app shows the answer
- **AND** the line below the answer is "Price: not available · 1,000 input + 200 output tokens"
- **AND** the sidebar shows "No price for 1 request."

#### Scenario: Model with a variable price
- **GIVEN** the price list gives the price -1 (variable price) for the model of a request
- **WHEN** the system calculates the price of the request
- **THEN** the price of the request is not available

### Requirement: Price format
The system SHALL show each price in US dollars with 6 decimal places, and SHALL show token counts with a comma as the thousands separator.

#### Scenario: Small price
- **WHEN** the price of a request is $0.0000027
- **THEN** the app shows "$0.000003"
