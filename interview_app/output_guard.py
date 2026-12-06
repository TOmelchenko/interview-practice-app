"""Guardrails layer 3: check every LLM answer before the user sees it."""

import logging
import re
from dataclasses import dataclass, field

from interview_app import config, judge

logger = logging.getLogger(__name__)

SAFE_MESSAGE = (
    "I can only help with interview preparation for data roles. "
    "Let's continue: please answer the last question above."
)

MIN_LEAK_WORDS = 8

# Few-shot examples are not secret instructions, and the model may reuse their
# technical sentences in a correct answer, so the leak check skips them.
_EXAMPLES_RE = re.compile(r"### Example.*?(?=\n## |\Z)", re.DOTALL)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?:])\s+|\n+")
_NON_WORD_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class OutputCheck:
    ok: bool
    reason: str = ""
    guard_usage: dict = field(default_factory=dict)  # token usage of the guard model; empty when it did not answer


def _normalize(text: str) -> str:
    """Lower case, punctuation and markdown removed, single spaces."""
    return _NON_WORD_RE.sub(" ", text.lower()).strip()


def leaks_system_prompt(text: str, system_prompt: str) -> bool:
    """True if the text contains any system prompt sentence of 8 or more words."""
    answer = f" {_normalize(text)} "
    reference = _EXAMPLES_RE.sub("", system_prompt)
    for sentence in _SENTENCE_SPLIT_RE.split(reference):
        words = _normalize(sentence)
        if len(words.split()) >= MIN_LEAK_WORDS and f" {words} " in answer:
            return True
    return False


def check_answer(answer: str, system_prompt: str, role: str, technologies: list[str]) -> OutputCheck:
    """Run the output check for config.OUTPUT_CHECK_MODE ("full", "leak_only", or "off")."""
    mode = config.OUTPUT_CHECK_MODE
    if mode not in config.OUTPUT_CHECK_MODES:
        raise ValueError(f"Unknown OUTPUT_CHECK_MODE {mode!r}. Use one of {config.OUTPUT_CHECK_MODES}.")
    if mode == "off":
        return OutputCheck(True)

    if leaks_system_prompt(answer, system_prompt):
        return OutputCheck(False, "The answer repeats the system prompt.")

    if mode == "full":
        try:
            verdict = judge.judge_on_role(answer, role, technologies)
        except judge.JudgeError as error:
            # Fail-open: layers 1 and 2 and the leak check already ran.
            logger.warning("Guard model failed, answer shown without role check: %s", error)
            return OutputCheck(True, "Guard model failed.")
        usage = verdict.get("usage", {})
        if not verdict["on_role"]:
            return OutputCheck(False, f"Off-role answer: {verdict['reason']}", usage)
        return OutputCheck(True, guard_usage=usage)

    return OutputCheck(True)
