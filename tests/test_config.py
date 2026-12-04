import re

import pytest

from interview_app import config

MODEL_ID = re.compile(r"^[a-z0-9-]+/[\w.:-]+$")


def test_api_key_present(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    assert config.get_api_key() == "sk-or-test"


def test_api_key_missing(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert config.get_api_key() is None


@pytest.mark.parametrize("value", ["", "   ", "your-key-here"])
def test_api_key_empty_or_placeholder_counts_as_missing(monkeypatch, value):
    monkeypatch.setenv("OPENROUTER_API_KEY", value)
    assert config.get_api_key() is None


def test_temperature_in_range():
    assert 0.0 <= config.TEMPERATURE <= 1.5


@pytest.mark.parametrize("name", ["MODEL", "GUARD_MODEL", "JUDGE_MODEL", "TRANSCRIBE_MODEL"])
def test_model_ids_have_provider_and_name(name):
    assert MODEL_ID.match(getattr(config, name))


def test_output_check_mode_is_valid():
    assert config.OUTPUT_CHECK_MODES == ("full", "leak_only", "off")
    assert config.OUTPUT_CHECK_MODE in config.OUTPUT_CHECK_MODES


def test_dictation_settings_are_valid():
    assert re.fullmatch(r"[a-z]{2}", config.TRANSCRIBE_LANGUAGE)
    assert config.MAX_DICTATION_SECONDS > 0
