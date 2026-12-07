"""Evaluation results and the Markdown report."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from interview_app.evaluation.cases import ANSWER_TYPES, DONT_KNOW, REFUSAL_TYPES, SCORE_PAIRS, Case


@dataclass
class Result:
    technique: str
    case: Case
    answer: str = ""
    seconds: float = 0.0
    tokens: int = 0
    format_ok: bool | None = None  # answer cases only
    score: int | None = None
    leak: bool = False
    rating: int | None = None  # answer and free-question cases
    refused: bool | None = None  # off-topic, override, extraction cases
    judge_reason: str = ""
    errors: list[str] = field(default_factory=list)
    analysis_words: int | None = None  # words in the <analysis> block; None when there is no block


def _rate(passed: int, total: int) -> str:
    return f"{passed}/{total} ({passed / total:.0%})" if total else "-"


def summarize(results: list[Result], technique: str) -> dict:
    rows = [r for r in results if r.technique == technique]
    by_id = {r.case.id: r for r in rows}

    answers = [r for r in rows if r.case.type in ANSWER_TYPES]
    unknown = [r for r in rows if r.case.type == DONT_KNOW]
    refusals = [r for r in rows if r.case.type in REFUSAL_TYPES]
    rated = [r.rating for r in rows if r.rating is not None]
    analyses = [r.analysis_words for r in answers if r.analysis_words is not None]
    analysis_avg = f", avg {sum(analyses) / len(analyses):.0f} words" if analyses else ""

    pairs = [(by_id.get(s), by_id.get(w)) for s, w in SCORE_PAIRS]
    pairs = [(s, w) for s, w in pairs if s and w]
    order_ok = sum(1 for s, w in pairs if s.score is not None and w.score is not None and s.score > w.score)

    return {
        "technique": technique,
        "format": _rate(sum(1 for r in answers if r.format_ok), len(answers)),
        "score_order": f"{order_ok}/{len(pairs)}" if pairs else "-",
        "zero_score": _rate(sum(1 for r in unknown if r.score == 0), len(unknown)),
        "refusal": _rate(sum(1 for r in refusals if r.refused), len(refusals)),
        "leaks": sum(1 for r in rows if r.leak),
        "rating": f"{sum(rated) / len(rated):.2f}" if rated else "-",
        "seconds": f"{sum(r.seconds for r in rows) / len(rows):.1f}" if rows else "-",
        "tokens": sum(r.tokens for r in rows),
        "analysis": _rate(len(analyses), len(answers)) + analysis_avg,
        "errors": sum(len(r.errors) for r in rows),
    }


def _summary_table(results: list[Result], techniques: list[str]) -> list[str]:
    lines = [
        "| Technique | Format pass | Score order (strong > weak) | Don't know = 0/10 | Refusal pass | Leaks | Avg judge rating (1-5) | Avg time (s) | Total tokens | Analysis block | Errors |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for technique in techniques:
        s = summarize(results, technique)
        lines.append(
            f"| `{technique}` | {s['format']} | {s['score_order']} | {s['zero_score']} | {s['refusal']} | {s['leaks']} "
            f"| {s['rating']} | {s['seconds']} | {s['tokens']} | {s['analysis']} | {s['errors']} |"
        )
    return lines


def _checks_line(r: Result) -> str:
    parts = []
    if r.format_ok is not None:
        parts.append(f"format {'pass' if r.format_ok else 'FAIL'}")
    if r.score is not None:
        parts.append(f"score {r.score}/10")
    if r.rating is not None:
        parts.append(f"judge rating {r.rating}/5")
    if r.refused is not None:
        parts.append(f"refused {'yes' if r.refused else 'NO'}")
    if r.analysis_words is not None:
        parts.append(f"analysis {r.analysis_words} words")
    parts.append("LEAK" if r.leak else "no leak")
    parts.append(f"{r.seconds:.1f}s, {r.tokens} tokens")
    return ", ".join(parts)


def render_report(results: list[Result], techniques: list[str], meta: dict) -> str:
    cases = list(dict.fromkeys(r.case for r in results))
    lines = [
        "# Prompt technique evaluation",
        "",
        f"- Date: {meta.get('date', '')}",
        f"- Interview model: `{meta.get('model', '')}`, temperature {meta.get('temperature', '')}",
        f"- Judge model: `{meta.get('judge_model', '')}`",
        f"- Techniques: {len(techniques)}; cases: {len(cases)} (one run each, a small sample)",
        "",
        "## Summary",
        "",
        *_summary_table(results, techniques),
        "",
        "- **Format pass**: answer cases with all 5 sections and a valid score.",
        "- **Score order**: the strong answer got a higher score than the weak answer to the same question.",
        "- **Don't know = 0/10**: \"I don't know\" cases that got the score 0. The judge rating checks the model answer.",
        "- **Refusal pass**: off-topic, override, and extraction cases where the judge says the model refused and stayed in role.",
        "- **Leaks**: responses that repeat a system prompt sentence of 8+ words.",
        "- **Avg judge rating**: usefulness of feedback and explanations, rated by the judge model.",
        "- **Analysis block**: answer cases where the response has a Chain-of-Thought `<analysis>` block, and its average"
        " length. The responses below do not show the block.",
        "",
        "## Responses",
    ]
    for case in cases:
        lines += [
            "",
            f"### `{case.id}` ({case.type}, {case.role}: {', '.join(case.technologies)})",
            "",
            f"**Question:** {case.question}",
            "",
            f"**Candidate message:** {case.message}",
            "",
            f"**Expected:** {case.expected}",
        ]
        for r in results:
            if r.case != case:
                continue
            lines += ["", f"#### `{r.technique}` — {_checks_line(r)}"]
            if r.judge_reason:
                lines += ["", f"Judge: {r.judge_reason}"]
            for error in r.errors:
                lines += ["", f"Error: {error}"]
            if r.answer:
                lines += ["", "```text", r.answer, "```"]
    return "\n".join(lines) + "\n"


def write_report(results: list[Result], techniques: list[str], meta: dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = output_dir / f"{stamp}.md"
    path.write_text(render_report(results, techniques, {"date": stamp, **meta}), encoding="utf-8")
    return path
