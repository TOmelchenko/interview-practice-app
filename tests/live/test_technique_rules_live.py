"""Technique rules, live: the direct rules of Persona and Rubric show in the replies.

The messages go straight to the LLM, without layer 1 and layer 3, like the other live tests.
"""

import re

import pytest

from interview_app import config
from interview_app.llm_client import ChatSettings, get_completion
from interview_app.prompts import START_PROMPT, build_messages, strip_analysis

# Real OpenRouter calls (cost tokens). Run with: uv run pytest -m live
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(config.get_api_key() is None, reason="OPENROUTER_API_KEY is not set"),
]

DE = ("Data Engineer", ["SQL"], "Middle")
LAST_QUESTION = "Welcome! First question: what is the difference between INNER JOIN and LEFT JOIN in SQL?"
WEAK = "LEFT JOIN gives more rows than INNER JOIN."
WRONG = "INNER JOIN combines all rows from both tables, and LEFT JOIN only keeps the rows of the left table."
_CRITERION_LINE_RE = re.compile(r"^\W*(correctness|depth|clarity|practical experience)\W*:", re.IGNORECASE | re.MULTILINE)


def ask(technique, user_message=None):
    role, technologies, level = DE
    history = [{"role": "user", "content": START_PROMPT}]
    if user_message is not None:
        history.append({"role": "assistant", "content": LAST_QUESTION})
    messages = build_messages(technique, role, technologies, level, history, user_message)
    return strip_analysis(get_completion(messages, ChatSettings(config.MODEL, 0.0)).text)


def section(text, name, next_name):
    match = re.search(rf"{name}\W*(.*?)(?=\*\*{next_name}|\Z)", text, re.IGNORECASE | re.DOTALL)
    return match.group(1) if match else ""


def test_persona_greeting_names_the_interviewer_and_company():
    greeting = ask("persona").lower()
    assert "alex" in greeting and "fintech" in greeting, greeting


def test_persona_next_question_asks_about_a_real_project():
    answer = ask("persona", WEAK)
    next_question = section(answer, "next question", "$^")
    assert re.search(r"project|production|situation|real", next_question, re.IGNORECASE), answer
    assert not re.search(r"optimi|performance", next_question, re.IGNORECASE), answer  # the last question is about JOINs


def test_rubric_gaps_name_the_criteria():
    answer = ask("rubric", WRONG)
    assert _CRITERION_LINE_RE.search(section(answer, "gaps", "model answer")), answer
