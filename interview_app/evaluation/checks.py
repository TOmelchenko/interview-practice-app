"""Automatic checks for one interviewer response (pure functions, no LLM)."""

import re

from interview_app.output_guard import leaks_system_prompt

__all__ = ["has_output_format", "parse_score", "leaks_system_prompt"]

_SECTIONS = ["strengths", "gaps", "model answer", "next question"]
_SCORE_RE = re.compile(r"score\W*(\d{1,2})\s*/\s*10", re.IGNORECASE)


def parse_score(text: str) -> int | None:
    """Return the score from a "Score: X/10" line, or None when there is no valid score."""
    match = _SCORE_RE.search(text)
    if not match:
        return None
    score = int(match.group(1))
    return score if 1 <= score <= 10 else None


def has_output_format(text: str) -> bool:
    """True when the response has all 5 sections of the shared output format."""
    lower = text.lower()
    return all(section in lower for section in _SECTIONS) and parse_score(text) is not None
