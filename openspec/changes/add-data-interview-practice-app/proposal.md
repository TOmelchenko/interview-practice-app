# Proposal

## Why

People who prepare for jobs in the data area (data engineer, database developer, BI developer, and similar) need a quick way to practice technical interviews for their exact role and tech stack. This project starts from an empty repository, so this change creates the first version of a simple web app that runs mock interviews with a Large Language Model (LLM) through OpenRouter. The assignment also requires at least 5 system prompts with different prompt techniques and a comparison to find the one that works best.

## What Changes

- Add a single-page Streamlit web app with no authorization (no login, no user accounts).
- Add a role selector with a fixed list of data-area roles.
- Add a technology selector whose options depend on the selected role (for example, Data Engineer → Apache Spark, Airflow, dbt, Kafka; BI Developer → Power BI, Tableau, DAX, Looker).
- Add an interview chat: the app asks interview questions for the selected role and technology, the user answers, and the LLM gives feedback and the next question. The user can also type a free question or topic for interview preparation.
- Add 5 system prompts, each with a different technique: Zero-shot, Few-shot, Chain-of-Thought, Persona (role prompting), and Rubric-based structured prompting. The active technique is one configuration value (`PROMPT_TECHNIQUE` in the config file). The UI does not show it, and the user cannot change it.
- Add an interview-prep user prompt template that the app fills with role, technology, level, and the user's message.
- Add a prompt evaluation command that runs all 5 techniques on the same test cases and writes a comparison report. The best technique becomes the default.
- Add an OpenRouter client that sends the prompts to a chat-completion model and returns the answer.
- Set the model and the temperature as configuration values (`MODEL` and `TEMPERATURE` in the config file). The UI does not show them, and the user cannot change them.
- Add a three-layer security guard:
  - Layer 1: a rule-based input check before the LLM call (empty input, length limit, prompt-injection patterns).
  - Layer 2: safety rules in every system prompt (refuse off-topic requests, ignore attempts to override the instructions).
  - Layer 3: an output check of every answer before display: a free system prompt leak check and a role check by a separate guard model. A blocked answer is replaced with a safe message. One config value, `OUTPUT_CHECK_MODE`, selects `full`, `leak_only` (no guard model tokens), or `off` (no output check).
- Add tests for off-topic requests and override attempts: offline tests for all 3 layers (with mocked LLM calls), and live tests against OpenRouter for every technique and for the guard model.
- Manage the Python version, dependencies, and commands with uv.
- Read the OpenRouter API key from an environment variable or `.env` file, never from source code.

## Capabilities

### New Capabilities

- `role-technology-selection`: The catalog of data-area roles and the technologies for each role, and the rules for how the user selects them before an interview starts.
- `interview-session`: The mock interview flow: prompt construction, question generation, answer feedback, chat history, and session reset.
- `prompt-strategies`: The 5 system prompt techniques, their shared safety rules and output format, and how the active technique is configured.
- `prompt-evaluation`: The command that compares the prompt techniques on a fixed set of cases and reports the results.
- `llm-gateway`: Communication with OpenRouter: API key handling, model and temperature settings, request and response handling, and error reporting.
- `guardrails`: Protection of the LLM conversation: input validation before the LLM call, off-topic refusal, resistance to instruction override, and the output check of every answer.

### Modified Capabilities

<!-- None. The project has no existing specs. -->

## Impact

- New code: Streamlit app entry point, role/technology catalog, prompt templates for 5 techniques, prompt evaluation command, OpenRouter client, input and output guards, and tests (unit, Streamlit AppTest, live).
- Tooling: `pyproject.toml`, `uv.lock`, `.python-version` (uv).
- New dependencies: `streamlit`, `openai` (Python SDK used with the OpenRouter OpenAI-compatible endpoint), `python-dotenv`; dev dependency `pytest`.
- External system: OpenRouter API (`https://openrouter.ai/api/v1`). Each call costs tokens on the user's OpenRouter account. With `OUTPUT_CHECK_MODE = "full"`, each user message makes 2 calls (interview model and guard model), so cost and wait time grow by about 30–50%. The evaluation command and live tests make many calls (about 100 per full run).
- Configuration: `OPENROUTER_API_KEY` environment variable, `.env.example` file; `MODEL`, `TEMPERATURE`, `PROMPT_TECHNIQUE`, `GUARD_MODEL`, and `OUTPUT_CHECK_MODE` in the config file. `.env` is already in `.gitignore`.

## Out of Scope

- User accounts and authorization.
- Persistent storage of sessions or results in a database.
- Voice input and scoring dashboards.
- Docker, cloud deployment, and CI pipelines.
