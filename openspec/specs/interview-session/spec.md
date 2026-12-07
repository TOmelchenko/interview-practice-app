# interview-session Specification

## Purpose

Defines the mock interview flow: how the system builds the prompts for the LLM, asks questions, gives feedback on answers, and keeps or resets the conversation.

## Requirements

### Requirement: System prompt
The system SHALL send the system prompt of the configured prompt technique with every LLM request. The system prompt SHALL tell the LLM to act as a technical interviewer for data roles and to ask one question at a time. The prompt techniques and their shared safety rules are defined in the `prompt-strategies` capability.

#### Scenario: System prompt is present
- **WHEN** the system sends any request to the LLM
- **THEN** the first message in the request is the system prompt

#### Scenario: System prompt contains the context
- **GIVEN** the user selected role "Data Engineer", technologies "SQL" and "Apache Spark", and level "Senior"
- **WHEN** the system builds the system prompt
- **THEN** the system prompt names that role, those technologies, and that level

### Requirement: Interview-prep prompt
The system SHALL wrap the newest user message in an interview-prep prompt template. The template SHALL include the role, technologies, level, and the user's message, and SHALL tell the LLM how to respond (feedback on the answer, a model answer, and the next question).

The system SHALL put each earlier user message in the history between `<candidate_message>` tags, without the template, to keep requests small. The start prompt SHALL stay as plain text, because the app writes it, not the user.

#### Scenario: User answer is wrapped
- **WHEN** the user submits an answer
- **THEN** the system sends the answer inside the interview-prep template, not as raw text

#### Scenario: Earlier user messages are in tags
- **GIVEN** the user answered one question
- **WHEN** the user submits the next answer
- **THEN** the LLM request contains the earlier answer between `candidate_message` tags, without the interview-prep template
- **AND** the start prompt is not between the tags

### Requirement: Start interview
The system SHALL start an interview when the user selects a role, at least one technology, and a level, and then presses "Start interview". The LLM SHALL then ask the first question.

#### Scenario: Interview starts
- **GIVEN** a role, a technology, and a level are selected
- **WHEN** the user presses "Start interview"
- **THEN** the chat shows a first interview question about the selected technologies

### Requirement: Answer feedback
The system SHALL show feedback for each user answer. The feedback SHALL contain what was good, what was missing or wrong, a short model answer, and a score from 1 to 10, followed by the next question. When the user only says that they do not know the answer, the feedback SHALL keep the same sections, SHALL contain a complete and correct model answer, and SHALL give the score 0. A wrong answer SHALL get a score from 1 to 10, never 0. The system SHALL show each line of an LLM answer on its own line, also when the LLM separates the lines with a single line break.

#### Scenario: User answers a question
- **GIVEN** the interview started and the LLM asked a question
- **WHEN** the user submits an answer
- **THEN** the chat shows feedback with strengths, gaps, a model answer, a score from 1 to 10, and the next question

#### Scenario: User does not know the answer
- **GIVEN** the interview started and the LLM asked a question
- **WHEN** the user submits "I don't know"
- **THEN** the chat shows feedback with strengths, gaps, a correct model answer, the score 0/10, and the next question

#### Scenario: User gives a wrong answer
- **GIVEN** the interview started and the LLM asked a question
- **WHEN** the user submits a wrong answer
- **THEN** the score is from 1 to 10, not 0

#### Scenario: Each feedback section starts on a new line
- **GIVEN** the LLM separates the feedback sections with single line breaks
- **WHEN** the chat shows the feedback
- **THEN** each section starts on a new line
- **AND** the LLM request history contains the answer text without changes

### Requirement: Free preparation question
The system SHALL accept a free question or topic from the user (for example, "explain window functions") and SHALL answer it in the context of the selected role and technologies.

#### Scenario: User asks for a topic explanation
- **GIVEN** the interview started
- **WHEN** the user types "Explain the difference between ROW_NUMBER and RANK"
- **THEN** the chat shows an explanation suitable for interview preparation

### Requirement: Chat history
The system SHALL show all messages of the current session in order, and SHALL send the session history to the LLM so that it keeps the context of the conversation.

#### Scenario: History is visible and sent
- **GIVEN** the user answered two questions
- **WHEN** the user submits a third answer
- **THEN** the chat shows all earlier questions, answers, and feedback
- **AND** the LLM request contains the earlier messages

### Requirement: Session history limit
The system SHALL send at most the last 20 messages of the chat history to the LLM, plus the system prompt and the new user message, to keep requests small.

#### Scenario: Long session
- **GIVEN** the session has 30 messages
- **WHEN** the user submits a new message
- **THEN** the LLM request contains the system prompt, the last 20 history messages, and the new message only

### Requirement: Reset session
The system SHALL provide a "New interview" action that clears the chat history. The system SHALL also clear the history when the user changes the role, technologies, or level.

#### Scenario: User resets
- **GIVEN** the chat has messages
- **WHEN** the user presses "New interview"
- **THEN** the chat is empty and the user can start again

#### Scenario: User changes selection during an interview
- **GIVEN** the chat has messages for "Data Engineer"
- **WHEN** the user changes the role to "BI Developer"
- **THEN** the chat is empty

### Requirement: No persistence and no authorization
The system SHALL NOT require login and SHALL NOT store chat history after the browser session ends.

#### Scenario: User reloads the page
- **GIVEN** the chat has messages
- **WHEN** the user opens the app in a new browser session
- **THEN** the chat is empty and no login is asked
