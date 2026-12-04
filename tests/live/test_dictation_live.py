"""Dictation, live: the real OpenRouter speech-to-text model writes down a short recorded answer.

The WAV file is a 3.5-second sentence made with the macOS `say` command:
"A CTE is a common table expression in SQL." The model often writes "CTE" wrong,
so the test checks the other words only.
"""

from pathlib import Path

import pytest

from interview_app import config
from interview_app.dictation import make_draft
from interview_app.llm_client import get_transcript

# Real OpenRouter calls (cost credits, about $0.00002 each). Run with: uv run pytest -m live
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(config.get_api_key() is None, reason="OPENROUTER_API_KEY is not set"),
]

AUDIO = (Path(__file__).parent / "data" / "cte_answer.wav").read_bytes()


def test_transcript_contains_the_spoken_words():
    text = get_transcript(AUDIO)
    print(f"\nTranscript: {text!r}")
    assert "common table expression" in text.lower()
    assert text == text.strip()


def test_draft_keeps_the_typed_text():
    draft = make_draft(AUDIO, "My answer:")
    assert draft.startswith("My answer: ")
    assert "common table expression" in draft.lower()
