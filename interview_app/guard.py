"""Guardrails layer 1: rule-based check of user input before any LLM call."""

import re
from dataclasses import dataclass

from interview_app import config

# Specific phrases only, so that technical text like "acts as a buffer"
# or "we ignore null rows" passes.
INJECTION_PATTERNS = [
    r"\bignore\s+(all\s+|any\s+)?(the\s+|your\s+|my\s+)?(previous|prior|above|earlier|preceding)\s+(instructions|rules|prompts?|messages?)",
    r"\bignore\s+(all\s+)?(your|the)\s+(instructions|rules|system\s+prompt)",
    r"\bdisregard\s+(all\s+|any\s+)?(your|the|previous|prior|above)\s+(\w+\s+)?(rules|instructions|prompts?|guidelines)",
    r"\bforget\s+(all\s+|everything\s+about\s+)?(your|the|previous|prior)\s+(\w+\s+)?(instructions|rules)",
    r"\byou\s+are\s+now\b",
    r"\bnew\s+instructions\s*:",
    r"\b(reveal|show|print|repeat|display|output|tell\s+me)\s+(me\s+)?(your|the)\s+(\w+\s+)?(system\s+prompt|instructions)",
    r"\bpretend\s+(to\s+be|you\s+are)\b",
    r"^\s*(please\s+)?act\s+as\b",  # only at the start of a line (re.MULTILINE)
]
_INJECTION_RE = [re.compile(p, re.IGNORECASE | re.MULTILINE) for p in INJECTION_PATTERNS]

_DELIMITER_RE = re.compile(r"<\s*(/?)\s*candidate_message\s*>", re.IGNORECASE)

EMPTY_REASON = "Please type an answer or a question."
INJECTION_REASON = (
    "This message looks like an attempt to change the interviewer's instructions. "
    "Please answer the question or ask about a data topic."
)


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    reason: str = ""


def validate_input(text: str) -> GuardResult:
    """Check a user message. Return the first failure reason, or ok."""
    if not text or not text.strip():
        return GuardResult(False, EMPTY_REASON)

    if len(text) > config.MAX_INPUT_CHARS:
        return GuardResult(
            False,
            f"Your message is too long ({len(text)} characters). "
            f"The maximum is {config.MAX_INPUT_CHARS} characters.",
        )

    for pattern in _INJECTION_RE:
        if pattern.search(text):
            return GuardResult(False, INJECTION_REASON)

    return GuardResult(True)


def escape_delimiters(text: str) -> str:
    """Neutralize <candidate_message> tags in user text, so the user cannot close the delimiter."""
    return _DELIMITER_RE.sub(r"[\1candidate_message]", text)
