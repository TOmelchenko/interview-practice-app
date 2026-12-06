"""Application settings.

All values here are developer settings. The UI does not show them,
and the user cannot change them. Edit this file to change them.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Only the .env in the project folder (not a .env in a parent folder).
# A key that is already in the environment wins.
PROJECT_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(PROJECT_ENV_FILE)

# --- OpenRouter -------------------------------------------------------------

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
APP_NAME = "Interview Practice App"  # sent as X-Title, shown in the OpenRouter dashboard
APP_URL = "http://localhost:8501"  # sent as HTTP-Referer

# The value in .env.example. We treat it as "no key".
API_KEY_PLACEHOLDER = "your-key-here"

# --- Interview model ----------------------------------------------------------

MODEL = "openai/gpt-4o-mini"
TEMPERATURE = 0.7  # valid range: 0.0-1.5
MAX_TOKENS = 800
TIMEOUT_SECONDS = 60

# Active system prompt technique. One of: zero_shot, few_shot,
# chain_of_thought, persona, rubric. Set to the winner of the evaluation.
PROMPT_TECHNIQUE = "zero_shot"

# --- Output check (guardrails layer 3) -----------------------------------------

# "full"      - leak check + role check by GUARD_MODEL + safe message
# "leak_only" - leak check + safe message, no guard model call (saves tokens)
# "off"       - no output check (for debugging only)
OUTPUT_CHECK_MODES = ("full", "leak_only", "off")
OUTPUT_CHECK_MODE = "leak_only"

GUARD_MODEL = "openai/gpt-4o-mini"  # fast and cheap: runs on every answer
GUARD_MAX_TOKENS = 100

# --- Dictation (speech to text) ---------------------------------------------------

# The only speech-to-text model on the account allow list. It does not take
# hints for technical words (keyterms: HTTP 400; prompt: no effect).
TRANSCRIBE_MODEL = "openai/whisper-large-v3-turbo"
TRANSCRIBE_LANGUAGE = "en"  # ISO-639-1 code; the interview is in English
MAX_DICTATION_SECONDS = 180  # longer recordings are rejected before the API call

# --- Price list (OpenRouter models endpoint) ---------------------------------------

# "output_modalities=all" also lists the speech-to-text models. No API key, no credits.
PRICES_URL = f"{OPENROUTER_BASE_URL}/models?output_modalities=all"
PRICE_CACHE_SECONDS = 3600  # the app gets the price list at most once in this time
PRICE_RETRY_SECONDS = 60  # wait after a failed price list request
PRICES_TIMEOUT_SECONDS = 10

# --- Evaluation and live tests only ----------------------------------------------

JUDGE_MODEL = "anthropic/claude-sonnet-5.5"  # stronger model for rating answers
JUDGE_MAX_TOKENS = 300

# --- Limits ----------------------------------------------------------------------

MAX_INPUT_CHARS = 2000
HISTORY_LIMIT = 20  # chat messages sent to the LLM, plus the system prompt


def get_api_key() -> str | None:
    """Return the OpenRouter API key, or None when it is not set."""
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not key or key == API_KEY_PLACEHOLDER:
        return None
    return key
