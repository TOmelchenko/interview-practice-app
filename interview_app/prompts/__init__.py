"""Prompt building: system prompts for the 5 techniques and the request messages."""

import re

from interview_app import config
from interview_app.guard import escape_delimiters
from interview_app.prompts.shared import (
    INTERVIEW_PREP_PROMPT,
    OUTPUT_FORMAT,
    SAFETY_RULES,
    START_PROMPT,
)
from interview_app.prompts.techniques import ALL_TECHNIQUES, Technique

TECHNIQUES: dict[str, Technique] = {t.id: t for t in ALL_TECHNIQUES}

_ANALYSIS_BLOCK_RE = re.compile(r"<analysis>.*?</analysis>", re.DOTALL | re.IGNORECASE)
_ANALYSIS_OPEN_RE = re.compile(r"<analysis>.*", re.DOTALL | re.IGNORECASE)
_CODE_FENCE = "```"
_SINGLE_LINE_BREAK_RE = re.compile(r"(?<!\n) *\n(?!\n)")  # not part of a blank line

__all__ = [
    "TECHNIQUES",
    "START_PROMPT",
    "build_system_prompt",
    "build_interview_prompt",
    "build_messages",
    "strip_analysis",
    "keep_line_breaks",
]


def _format_technologies(technologies: list[str]) -> str:
    return ", ".join(technologies)


def build_system_prompt(technique: str, role: str, technologies: list[str], level: str) -> str:
    """Technique part + shared safety rules + shared output format."""
    part = TECHNIQUES[technique].template.format(
        role=role, technologies=_format_technologies(technologies), level=level
    )
    return f"{part}\n\n{SAFETY_RULES}\n\n{OUTPUT_FORMAT}"


def build_interview_prompt(role: str, technologies: list[str], level: str, user_message: str) -> str:
    """Wrap a user message in the interview-prep template. The user text is escaped first."""
    return INTERVIEW_PREP_PROMPT.format(
        role=role,
        technologies=_format_technologies(technologies),
        level=level,
        user_message=escape_delimiters(user_message),
    )


def _wrap_history_message(user_message: str) -> str:
    """An earlier user message: only the tags, not the whole template, to keep requests small."""
    return f"<candidate_message>\n{escape_delimiters(user_message)}\n</candidate_message>"


def build_messages(
    technique: str,
    role: str,
    technologies: list[str],
    level: str,
    history: list[dict],
    user_message: str | None = None,
) -> list[dict]:
    """System prompt + the last HISTORY_LIMIT history messages + the newest user message (wrapped).

    `history` items are {"role": ..., "content": ...} dicts with raw text. Earlier user messages
    go between the candidate_message tags too, so that they never act as instructions.
    The start prompt comes from the app, so it stays as it is.
    Leave `user_message` out when the last history message is already the request (the start prompt).
    """
    messages = [
        {"role": "system", "content": build_system_prompt(technique, role, technologies, level)}
    ]
    for m in history[-config.HISTORY_LIMIT :]:
        content = m["content"]
        if m["role"] == "user" and content != START_PROMPT:
            content = _wrap_history_message(content)
        messages.append({"role": m["role"], "content": content})
    if user_message is not None:
        messages.append(
            {"role": "user", "content": build_interview_prompt(role, technologies, level, user_message)}
        )
    return messages


def strip_analysis(text: str) -> str:
    """Remove the hidden Chain-of-Thought <analysis> block. Text without a block stays unchanged."""
    text = _ANALYSIS_BLOCK_RE.sub("", text)
    text = _ANALYSIS_OPEN_RE.sub("", text)  # an analysis that was cut off by the token limit
    return text.strip()


def keep_line_breaks(text: str) -> str:
    """Show each line of an LLM answer on its own line in Markdown.

    Markdown shows a single line break as a space, so the feedback sections would join
    into one paragraph. A single line break gets 2 spaces before it (a Markdown hard break).
    Blank lines and code blocks stay unchanged.
    """
    parts = text.split(_CODE_FENCE)
    parts[::2] = [_SINGLE_LINE_BREAK_RE.sub("  \n", part) for part in parts[::2]]  # outside code blocks
    return _CODE_FENCE.join(parts)
