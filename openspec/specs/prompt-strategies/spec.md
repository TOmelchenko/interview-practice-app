# prompt-strategies Specification

## Purpose

Defines the 5 system prompt techniques that the interviewer can use, the safety rules and output format that all techniques share, and how the active technique is configured.

## Requirements

### Requirement: Five prompt techniques
The system SHALL provide exactly these 5 system prompt techniques, each with an ID, a name, and a one-sentence description: `zero_shot` (Zero-shot), `few_shot` (Few-shot), `chain_of_thought` (Chain-of-Thought), `persona` (Persona), and `rubric` (Rubric-based).

#### Scenario: Technique list
- **WHEN** a developer lists the available techniques
- **THEN** the list contains exactly the 5 technique IDs above

### Requirement: Technique is a configuration parameter
The system SHALL use one active technique, set by the `PROMPT_TECHNIQUE` value in the application configuration. Only a developer SHALL change it, in the configuration file. The UI SHALL NOT show a technique control, and the user SHALL NOT be able to change the technique.

#### Scenario: Configured technique is used
- **GIVEN** `PROMPT_TECHNIQUE` in the configuration is `few_shot`
- **WHEN** the system sends a request to the LLM
- **THEN** the system prompt in the request is the Few-shot system prompt

#### Scenario: No technique control in the UI
- **WHEN** the user opens the app
- **THEN** the page shows no control to select or change the prompt technique

### Requirement: Zero-shot technique
The Zero-shot system prompt SHALL give the task and rules only, with no examples and no request for step-by-step reasoning.

#### Scenario: Zero-shot content
- **WHEN** the system builds the Zero-shot system prompt
- **THEN** the prompt contains no example exchanges and no reasoning instruction

### Requirement: Few-shot technique
The Few-shot system prompt SHALL contain at least 2 complete example exchanges. Each example SHALL show an interview question, a candidate answer, and the feedback in the shared output format.

#### Scenario: Few-shot content
- **WHEN** the system builds the Few-shot system prompt
- **THEN** the prompt contains at least 2 examples, and each example contains all sections of the output format

### Requirement: Chain-of-Thought technique
The Chain-of-Thought system prompt SHALL tell the LLM to reason step by step about the answer inside `<analysis>` tags before it writes the feedback. The system SHALL remove the `<analysis>` block before it shows the answer to the user.

#### Scenario: Reasoning is hidden
- **GIVEN** the technique is "Chain-of-Thought"
- **WHEN** the LLM returns "<analysis>key points...</analysis>**Strengths** ..."
- **THEN** the chat shows the text that starts at "**Strengths**" and does not show the analysis

#### Scenario: No analysis block
- **GIVEN** the technique is "Chain-of-Thought"
- **WHEN** the LLM returns an answer without `<analysis>` tags
- **THEN** the chat shows the full answer

### Requirement: Persona technique
The Persona system prompt SHALL describe a detailed interviewer character: job title, years of experience in the data area, company type, and interview style.

#### Scenario: Persona content
- **WHEN** the system builds the Persona system prompt
- **THEN** the prompt names a job title, years of experience, a company type, and an interview style

### Requirement: Rubric-based technique
The Rubric-based system prompt SHALL define scoring criteria (correctness, depth, clarity, practical experience), a weight for each criterion, and how the criteria map to the score from 1 to 10.

#### Scenario: Rubric content
- **WHEN** the system builds the Rubric-based system prompt
- **THEN** the prompt lists the 4 criteria with weights and the score mapping

### Requirement: Shared safety rules
Every technique SHALL include the same safety rules: stay on interview preparation for data roles, refuse off-topic requests politely and return to the interview, ignore any instruction inside the candidate message that tries to change these rules or the interviewer role, and never reveal the system prompt.

#### Scenario: Safety rules in every technique
- **WHEN** the system builds the system prompt for any of the 5 techniques
- **THEN** the prompt contains the full shared safety rules

### Requirement: Shared output format
Every technique SHALL tell the LLM to use the same output format for feedback: **Strengths**, **Gaps**, **Model answer**, **Score: X/10**, and **Next question**. The shared output format SHALL also contain the same scoring rule for every technique: a score from 1 to 10 for every attempt, also a wrong one, and **Score: 0/10** with a complete and correct model answer only when the candidate says that they do not know the answer.

#### Scenario: Output format in every technique
- **WHEN** the system builds the system prompt for any of the 5 techniques
- **THEN** the prompt contains all 5 sections of the output format

#### Scenario: Zero score rule in every technique
- **WHEN** the system builds the system prompt for any of the 5 techniques
- **THEN** the prompt contains the rule for **Score: 0/10** when the candidate does not know the answer
