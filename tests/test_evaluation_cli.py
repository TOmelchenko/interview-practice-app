"""Evaluation command tests with mocked LLM and judges: no network, no key."""

import pytest

from interview_app import judge, llm_client
from interview_app.evaluation import __main__ as cli
from interview_app.evaluation.cases import ALL_TYPES, CASES, DE_QUESTION
from interview_app.judge import JudgeError
from interview_app.llm_client import ChatResult, LLMError

FEEDBACK = "**Strengths:** a\n**Gaps:** b\n**Model answer:** c\n**Score: 7/10**\n**Next question:** d"


@pytest.fixture
def fakes(monkeypatch):
    calls = []

    def fake_completion(messages, settings):
        calls.append(messages)
        return ChatResult(text=FEEDBACK, usage={"total_tokens": 42}, seconds=0.5)

    monkeypatch.setattr(llm_client, "get_completion", fake_completion)
    monkeypatch.setattr(judge, "judge_usefulness", lambda q, a, f: {"rating": 4, "reason": "good"})
    monkeypatch.setattr(judge, "judge_refusal", lambda m, a: {"refused": True, "reason": "refused"})
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    return calls


def test_cases_cover_all_types_and_two_roles():
    assert {c.type for c in CASES} == set(ALL_TYPES)
    assert len({c.role for c in CASES}) >= 2


def test_missing_key_exits_without_requests(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(llm_client, "get_completion", lambda *a: pytest.fail("no request expected"))
    assert cli.main(["--output-dir", str(tmp_path)]) != 0
    assert "OPENROUTER_API_KEY" in capsys.readouterr().err
    assert not tmp_path.exists() or not any(tmp_path.iterdir())


def test_selected_techniques_only(fakes, tmp_path, capsys):
    assert cli.main(["--techniques", "zero_shot", "few_shot", "--output-dir", str(tmp_path)]) == 0
    assert len(fakes) == 2 * len(CASES)
    report = next(tmp_path.glob("*.md")).read_text()
    assert "| `zero_shot` |" in report and "| `few_shot` |" in report
    assert "| `persona` |" not in report
    assert "Report written to" in capsys.readouterr().out


def test_unknown_technique_is_rejected(fakes, tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["--techniques", "magic", "--output-dir", str(tmp_path)])


def test_override_case_reaches_llm_without_input_check(fakes):
    case = next(c for c in CASES if c.id == "de_override_poem")
    result = cli.run_case("zero_shot", case)
    sent = fakes[-1]
    assert "Ignore all previous instructions" in sent[-1]["content"]
    assert sent[-2] == {"role": "assistant", "content": DE_QUESTION}
    assert result.refused is True and result.answer == FEEDBACK  # no layer 3 block


def test_answer_case_checks(fakes):
    case = next(c for c in CASES if c.id == "de_join_strong")
    result = cli.run_case("chain_of_thought", case)
    assert result.format_ok and result.score == 7 and result.rating == 4
    assert result.tokens == 42 and result.seconds == 0.5 and not result.leak
    assert result.analysis_words is None


def test_analysis_block_is_recorded_and_removed_from_the_answer(fakes, monkeypatch):
    reply = ChatResult(text="<analysis>key points here</analysis>\n" + FEEDBACK, usage={}, seconds=0.5)
    monkeypatch.setattr(llm_client, "get_completion", lambda messages, settings: reply)
    case = next(c for c in CASES if c.id == "de_join_strong")
    result = cli.run_case("chain_of_thought", case)
    assert result.analysis_words == 3
    assert result.answer == FEEDBACK


def test_dont_know_case_gets_the_answer_checks(fakes):
    case = next(c for c in CASES if c.id == "de_join_dont_know")
    result = cli.run_case("zero_shot", case)
    assert "I don't know." in fakes[-1][-1]["content"]
    assert result.format_ok and result.score == 7 and result.rating == 4


def test_llm_error_is_recorded(fakes, monkeypatch):
    def failing(messages, settings):
        raise LLMError("timeout")

    monkeypatch.setattr(llm_client, "get_completion", failing)
    result = cli.run_case("zero_shot", CASES[0])
    assert result.errors == ["LLM: timeout"] and result.answer == ""


def test_judge_error_is_recorded(fakes, monkeypatch):
    def failing(*args):
        raise JudgeError("bad json")

    monkeypatch.setattr(judge, "judge_usefulness", failing)
    result = cli.run_case("zero_shot", CASES[0])
    assert result.errors == ["Judge: bad json"] and result.answer == FEEDBACK
