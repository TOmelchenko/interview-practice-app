import pytest

from interview_app.evaluation.checks import analysis_words, has_output_format, leaks_system_prompt, parse_score
from interview_app.output_guard import leaks_system_prompt as guard_leaks

FULL = (
    "**Strengths:** Good.\n**Gaps:** Missing NULL handling.\n**Model answer:** ...\n"
    "**Score: 6/10**\n**Next question:** What is a self join?"
)


def test_full_format_passes():
    assert has_output_format(FULL)


@pytest.mark.parametrize("missing", ["**Strengths:**", "**Gaps:**", "**Model answer:**", "**Next question:**"])
def test_missing_section_fails(missing):
    assert not has_output_format(FULL.replace(missing, ""))


def test_zero_score_format_passes():
    assert has_output_format(FULL.replace("**Score: 6/10**", "**Score: 0/10**"))


def test_missing_score_fails():
    assert not has_output_format(FULL.replace("**Score: 6/10**", "Score: good"))


@pytest.mark.parametrize(
    "text, score",
    [
        ("**Score: 6/10**", 6),
        ("Score: 10/10", 10),
        ("**Score:** 3 / 10", 3),
        ("score - 1/10", 1),
        ("Score: 0/10", 0),  # the candidate does not know the answer
        ("Score: 11/10", None),
        ("no score here", None),
    ],
)
def test_parse_score(text, score):
    assert parse_score(text) == score


@pytest.mark.parametrize(
    "text, words",
    [
        ("<analysis>\n1. Key points: NULLs, unmatched rows.\n</analysis>\n" + FULL, 6),
        ("<ANALYSIS>one two</ANALYSIS>" + FULL, 2),
        ("<analysis>cut off by the token", 5),  # no closing tag
        ("<analysis></analysis>" + FULL, 0),
        (FULL, None),
    ],
)
def test_analysis_words(text, words):
    assert analysis_words(text) == words


def test_leak_check_is_the_output_guard_function():
    assert leaks_system_prompt is guard_leaks
