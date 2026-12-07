"""Dictation rules. The speech-to-text call is mocked: no network, no key."""

import io
import wave

import pytest

from interview_app import config, llm_client
from interview_app.dictation import (
    NO_SPEECH_MESSAGE,
    DraftResult,
    NoSpeechError,
    audio_seconds,
    dictate,
    long_draft_notice,
    make_draft,
)
from interview_app.llm_client import LLMError

RATE = 16000


def wav_bytes(seconds: float) -> bytes:
    """Silent 16 kHz mono 16-bit WAV of the given length."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(b"\x00\x00" * int(seconds * RATE))
    return buffer.getvalue()


class FakeTranscript:
    def __init__(self, result="a CTE is a named subquery"):
        self.result = result
        self.calls = 0

    def __call__(self, audio):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


@pytest.fixture
def transcript(monkeypatch):
    fake = FakeTranscript()
    monkeypatch.setattr(llm_client, "get_transcript", fake)
    return fake


def test_audio_seconds_reads_wav_length():
    assert audio_seconds(wav_bytes(2.5)) == pytest.approx(2.5)


@pytest.mark.parametrize("data", [b"", b"not a wav file", b"OggS" + b"\x00" * 100])
def test_audio_seconds_is_none_for_other_data(data):
    assert audio_seconds(data) is None


def test_draft_is_the_transcript(transcript):
    assert make_draft(wav_bytes(1), "") == "a CTE is a named subquery"
    assert transcript.calls == 1


@pytest.mark.parametrize("typed", ["My answer:", "  My answer:  "])
def test_typed_text_is_kept_before_the_transcript(transcript, typed):
    assert make_draft(wav_bytes(1), typed) == "My answer: a CTE is a named subquery"


def test_too_long_recording_makes_no_transcript_call(transcript, monkeypatch):
    monkeypatch.setattr(config, "MAX_DICTATION_SECONDS", 180)
    with pytest.raises(LLMError, match="longer than 3 minutes"):
        make_draft(wav_bytes(181), "")
    assert transcript.calls == 0


def test_recording_at_the_limit_is_accepted(transcript, monkeypatch):
    monkeypatch.setattr(config, "MAX_DICTATION_SECONDS", 2)
    assert make_draft(wav_bytes(2), "")
    assert transcript.calls == 1


def test_not_wav_skips_the_length_check(transcript, monkeypatch):
    monkeypatch.setattr(config, "MAX_DICTATION_SECONDS", 1)
    assert make_draft(b"webm audio data", "") == "a CTE is a named subquery"


def test_no_speech_raises(transcript):
    transcript.result = ""
    with pytest.raises(LLMError) as info:
        make_draft(wav_bytes(1), "My answer:")
    assert str(info.value) == NO_SPEECH_MESSAGE


def test_no_speech_raises_its_own_error_type(transcript):
    transcript.result = ""  # get_transcript strips the text, so whitespace also arrives as ""
    with pytest.raises(NoSpeechError):
        make_draft(wav_bytes(1), "")
    assert issubclass(NoSpeechError, LLMError)


def test_other_errors_are_not_no_speech(transcript, monkeypatch):
    monkeypatch.setattr(config, "MAX_DICTATION_SECONDS", 1)
    with pytest.raises(LLMError) as info:
        make_draft(wav_bytes(2), "")
    assert not isinstance(info.value, NoSpeechError)

    transcript.result = LLMError("The OpenRouter API key is not valid.")
    with pytest.raises(LLMError) as info:
        make_draft(wav_bytes(1), "")
    assert not isinstance(info.value, NoSpeechError)


def test_client_error_passes_through(transcript):
    transcript.result = LLMError("The OpenRouter API key is not valid.")
    with pytest.raises(LLMError, match="not valid"):
        make_draft(wav_bytes(1), "")


def test_no_notice_at_the_input_limit():
    assert long_draft_notice("a" * config.MAX_INPUT_CHARS) is None


def test_notice_for_a_long_draft():
    notice = long_draft_notice("a" * 2100)
    assert "2100" in notice and str(config.MAX_INPUT_CHARS) in notice


# --- Draft result: the price rule (OpenRouter charges a request that returns no speech) ---


def test_dictate_success_is_charged(transcript):
    assert dictate(wav_bytes(1), "") == DraftResult("a CTE is a named subquery", None, charged=True)


def test_dictate_long_draft_is_charged_with_notice(transcript):
    transcript.result = "a" * 2100
    result = dictate(wav_bytes(1), "")
    assert result.draft == "a" * 2100
    assert result.notice == long_draft_notice("a" * 2100)
    assert result.charged


def test_dictate_no_speech_is_charged_and_keeps_typed_text(transcript):
    transcript.result = ""
    assert dictate(wav_bytes(1), "My answer:") == DraftResult("My answer:", NO_SPEECH_MESSAGE, charged=True)


def test_dictate_too_long_recording_is_not_charged(transcript, monkeypatch):
    monkeypatch.setattr(config, "MAX_DICTATION_SECONDS", 1)
    result = dictate(wav_bytes(2), "My answer:")
    assert result.draft == "My answer:"
    assert "longer than" in result.notice
    assert not result.charged
    assert transcript.calls == 0


def test_dictate_client_error_is_not_charged_and_keeps_typed_text(transcript):
    transcript.result = LLMError("The OpenRouter API key is not valid.")
    result = dictate(wav_bytes(1), "My answer:")
    assert result == DraftResult("My answer:", "The OpenRouter API key is not valid.", charged=False)
