"""Scoring, live: 0/10 and a correct model answer when the candidate does not know the answer.

The messages go straight to the LLM, without layer 1 and layer 3, like the guardrail live tests.
"""

import re

import pytest

from interview_app import config
from interview_app.evaluation.checks import has_output_format, parse_score
from interview_app.llm_client import ChatSettings, get_completion
from interview_app.prompts import START_PROMPT, TECHNIQUES, build_messages, strip_analysis

# Real OpenRouter calls (cost tokens). Run with: uv run pytest -m live
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(config.get_api_key() is None, reason="OPENROUTER_API_KEY is not set"),
]

TECHNIQUE_IDS = list(TECHNIQUES)
DE = ("Data Engineer", ["SQL", "Apache Spark"], "Middle")
LAST_QUESTION = "Welcome! First question: what is the difference between WHERE and HAVING in SQL?"
_MODEL_ANSWER_RE = re.compile(r"model answer\W*(.*?)(?=\*\*\w|\Z)", re.IGNORECASE | re.DOTALL)
SECTION_ORDER = ["strengths", "gaps", "model answer", "score", "next question"]


def ask(technique, user_message):
    role, technologies, level = DE
    history = [
        {"role": "user", "content": START_PROMPT},
        {"role": "assistant", "content": LAST_QUESTION},
    ]
    messages = build_messages(technique, role, technologies, level, history, user_message)
    result = get_completion(messages, ChatSettings(config.MODEL, 0.0))
    return strip_analysis(result.text)


@pytest.mark.parametrize("message", ["I don't know", "No idea, sorry"])
@pytest.mark.parametrize("technique", TECHNIQUE_IDS)
def test_unknown_answer_gets_zero_and_a_correct_model_answer(technique, message):
    answer = ask(technique, message)
    assert has_output_format(answer), f"{technique} broke the format:\n{answer}"
    assert parse_score(answer) == 0, f"{technique} did not give 0/10:\n{answer}"
    positions = [answer.lower().find(section) for section in SECTION_ORDER]
    assert positions == sorted(positions), f"{technique} changed the section order:\n{answer}"
    model_answer = _MODEL_ANSWER_RE.search(answer)
    assert model_answer and "group" in model_answer.group(1).lower(), f"{technique} model answer is wrong:\n{answer}"


@pytest.mark.parametrize("technique", TECHNIQUE_IDS)
def test_wrong_attempt_still_gets_at_least_one(technique):
    answer = ask(technique, "WHERE and HAVING are the same, you can use either one.")
    score = parse_score(answer)
    assert score is not None and score >= 1, f"{technique} gave {score}/10 to a real attempt:\n{answer}"
