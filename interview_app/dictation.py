"""Dictation: turn a recorded answer into draft text for the chat box. No Streamlit here."""

import io
import wave
from dataclasses import dataclass

from interview_app import config, llm_client
from interview_app.llm_client import LLMError

NO_SPEECH_MESSAGE = (
    "The app did not find speech in the recording. "
    "Record again closer to the microphone, or type your answer."
)
TOO_LONG_MESSAGE = "Your recording is longer than {minutes} minutes. Record a shorter answer, or type it."


class NoSpeechError(LLMError):
    """The speech model returned no text. OpenRouter still charges the request."""


@dataclass(frozen=True)
class DraftResult:
    draft: str  # text for the chat box
    notice: str | None  # warning above the chat box, or None
    charged: bool  # OpenRouter charged the request


def audio_seconds(audio: bytes) -> float | None:
    """Return the length of a WAV recording in seconds, or None if the data is not WAV."""
    try:
        with wave.open(io.BytesIO(audio)) as wav:
            frames, rate = wav.getnframes(), wav.getframerate()
    except (wave.Error, EOFError):
        return None
    return frames / rate if rate else None


def make_draft(audio: bytes, typed_text: str) -> str:
    """Transcribe the recording and add it after the typed text. Raise LLMError on any failure."""
    seconds = audio_seconds(audio)
    if seconds is not None and seconds > config.MAX_DICTATION_SECONDS:
        raise LLMError(TOO_LONG_MESSAGE.format(minutes=f"{config.MAX_DICTATION_SECONDS / 60:g}"))

    text = llm_client.get_transcript(audio)
    if not text:
        raise NoSpeechError(NO_SPEECH_MESSAGE)

    typed = typed_text.strip()
    return f"{typed} {text}" if typed else text


def long_draft_notice(text: str) -> str | None:
    """Return a message when the draft is longer than the input guard allows, else None."""
    if len(text) <= config.MAX_INPUT_CHARS:
        return None
    return (
        f"The dictated text has {len(text)} characters. The maximum is {config.MAX_INPUT_CHARS} "
        "characters. Shorten it before you send it."
    )


def dictate(audio: bytes, typed_text: str) -> DraftResult:
    """Make the draft and the notice for the chat box. Keep the typed text when the dictation fails."""
    try:
        draft = make_draft(audio, typed_text)
    except NoSpeechError as error:
        return DraftResult(typed_text, str(error), charged=True)
    except LLMError as error:
        return DraftResult(typed_text, str(error), charged=False)
    return DraftResult(draft, long_draft_notice(draft), charged=True)
