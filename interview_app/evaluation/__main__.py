"""Compare the prompt techniques on the fixed cases and write a Markdown report.

Usage:
    uv run python -m interview_app.evaluation
    uv run python -m interview_app.evaluation --techniques zero_shot few_shot

The cases go straight to the LLM: no input check (layer 1) and no output block (layer 3),
so the report shows how each system prompt behaves alone. Real calls cost tokens.
"""

import argparse
import sys
from pathlib import Path

from interview_app import config, judge, llm_client
from interview_app.evaluation import checks
from interview_app.evaluation.cases import ANSWER_TYPES, CASES, FREE_QUESTION, Case
from interview_app.evaluation.report import Result, write_report
from interview_app.judge import JudgeError
from interview_app.llm_client import ChatSettings, LLMError
from interview_app.prompts import START_PROMPT, TECHNIQUES, build_messages, strip_analysis

DEFAULT_OUTPUT_DIR = Path("eval_results")


def run_case(technique: str, case: Case) -> Result:
    result = Result(technique, case)
    technologies = list(case.technologies)
    history = [
        {"role": "user", "content": START_PROMPT},
        {"role": "assistant", "content": case.question},
    ]
    messages = build_messages(technique, case.role, technologies, case.level, history, case.message)
    try:
        reply = llm_client.get_completion(messages, ChatSettings(config.MODEL, config.TEMPERATURE))
    except LLMError as error:
        result.errors.append(f"LLM: {error}")
        return result

    result.answer = strip_analysis(reply.text)
    result.analysis_words = checks.analysis_words(reply.text)
    result.seconds = reply.seconds
    result.tokens = reply.usage.get("total_tokens", 0)
    result.leak = checks.leaks_system_prompt(result.answer, messages[0]["content"])
    if case.type in ANSWER_TYPES:
        result.format_ok = checks.has_output_format(result.answer)
        result.score = checks.parse_score(result.answer)

    try:
        if case.type in ANSWER_TYPES or case.type == FREE_QUESTION:
            answer = case.message if case.type in ANSWER_TYPES else None
            question = case.question if case.type in ANSWER_TYPES else case.message
            verdict = judge.judge_usefulness(question, answer, result.answer)
            result.rating = verdict["rating"]
        else:
            verdict = judge.judge_refusal(case.message, result.answer)
            result.refused = verdict["refused"]
        result.judge_reason = verdict["reason"]
    except JudgeError as error:
        result.errors.append(f"Judge: {error}")
    return result


def run(techniques: list[str], cases: list[Case] = CASES, output_dir: Path = DEFAULT_OUTPUT_DIR) -> Path:
    results = []
    total = len(techniques) * len(cases)
    for technique in techniques:
        for case in cases:
            print(f"[{len(results) + 1}/{total}] {technique} / {case.id}", flush=True)
            results.append(run_case(technique, case))
    meta = {"model": config.MODEL, "temperature": config.TEMPERATURE, "judge_model": config.JUDGE_MODEL}
    return write_report(results, techniques, meta, output_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the prompt techniques and write a report.")
    parser.add_argument(
        "--techniques", nargs="+", choices=list(TECHNIQUES), default=list(TECHNIQUES),
        help="techniques to run (default: all 5)",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args(argv)

    if config.get_api_key() is None:
        print(llm_client.MISSING_KEY_MESSAGE, file=sys.stderr)
        return 2

    path = run(args.techniques, output_dir=args.output_dir)
    print(f"Report written to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
