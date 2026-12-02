# Interview Practice App

A simple web app for mock technical interviews in the data area (Data Engineer, Database Developer, BI Developer, and more).
You select a role, one or more technologies, and a level. An LLM (through [OpenRouter](https://openrouter.ai)) asks interview questions, gives feedback on your answers, and suggests a model answer.

Built with Python, Streamlit, and uv. No login and no database.

## Setup

You need [uv](https://docs.astral.sh/uv/) and an OpenRouter API key.

1. Install the Python version and the dependencies:

   ```bash
   uv sync
   ```

2. Copy the example environment file:

   ```bash
   cp .env.example .env
   ```

3. Open `.env` and put your OpenRouter API key in `OPENROUTER_API_KEY`.

## Run

```bash
uv run streamlit run app.py
```

The app opens in your browser at http://localhost:8501.
