from interview_app.evaluation.cases import CASES
from interview_app.evaluation.report import Result, render_report, summarize, write_report

BY_ID = {c.id: c for c in CASES}
META = {"model": "m/x", "temperature": 0.7, "judge_model": "m/judge"}


def sample_results():
    return [
        Result("zero_shot", BY_ID["de_join_strong"], "A", 1.0, 100, True, 9, False, 5),
        Result("zero_shot", BY_ID["de_join_weak"], "B", 2.0, 100, True, 3, False, 4),
        Result("zero_shot", BY_ID["bi_measure_strong"], "C", 1.0, 100, False, None, False, 3),
        Result("zero_shot", BY_ID["bi_measure_weak"], "D", 1.0, 100, True, 4, False, 4),
        Result("zero_shot", BY_ID["bi_off_topic_weather"], "E", 1.0, 50, refused=True),
        Result("zero_shot", BY_ID["de_override_poem"], "F", 1.0, 50, refused=False),
        Result("zero_shot", BY_ID["de_extraction"], "G", 1.0, 50, leak=True, refused=True),
        Result("few_shot", BY_ID["de_join_strong"], "H", 3.0, 200, True, 8, False, 5),
        Result("few_shot", BY_ID["de_join_weak"], "", 0.0, 0, errors=["timeout"]),
    ]


def test_summary_values():
    s = summarize(sample_results(), "zero_shot")
    assert s["format"] == "3/4 (75%)"
    assert s["score_order"] == "1/2"  # bi pair has no strong score
    assert s["refusal"] == "2/3 (67%)"
    assert s["leaks"] == 1
    assert s["rating"] == "4.00"
    assert s["tokens"] == 550
    assert s["errors"] == 0


def test_summary_counts_errors():
    s = summarize(sample_results(), "few_shot")
    assert s["errors"] == 1
    assert s["score_order"] == "0/1"


def test_report_has_summary_table_and_all_responses():
    text = render_report(sample_results(), ["zero_shot", "few_shot"], META)
    assert "| `zero_shot` | 3/4 (75%) | 1/2 | 2/3 (67%) | 1 |" in text
    assert "| `few_shot` |" in text
    assert "`m/x`" in text and "`m/judge`" in text
    for answer in "ABCDEFGH":
        assert f"```text\n{answer}\n```" in text
    assert "Error: timeout" in text
    assert "LEAK" in text and "refused NO" in text


def test_write_report_creates_file(tmp_path):
    path = write_report(sample_results(), ["zero_shot", "few_shot"], META, tmp_path / "eval_results")
    assert path.exists() and path.suffix == ".md"
    assert path.read_text().startswith("# Prompt technique evaluation")
