# Why the prompt techniques look similar in the app

When you change `PROMPT_TECHNIQUE` in `interview_app/config.py`, the app works with the new technique from the next message. You do not need to restart the app. But the questions and the feedback change only a little. This page explains why, and how to compare the techniques correctly.

The tests on this page used `openai/gpt-4o-mini` (2026-12-02).

## What the technique changes

The app makes 2 kinds of requests. Both use the same system prompt (the hidden instruction text that the app sends before the chat):

1. **The start request**: the greeting and the first question.
2. **Each answer**: the feedback, which ends with **Next question**. So every question after the first one is part of a feedback reply.

What each technique part tells the model (`interview_app/prompts/techniques.py`):

| Technique | Questions | Feedback and score |
|---|---|---|
| `zero_shot` | General rule: one question at a time, difficulty for the level | General rule: give feedback after each answer |
| `few_shot` | Small effect: the 2 examples end with a sample "Next question" | **Main effect:** the 2 examples show the tone, depth, and scores to copy |
| `chain_of_thought` | No effect: the prompt says "no analysis when you only ask a question" | **Main effect:** hidden reasoning (key points, then compare, then score) before the feedback |
| `persona` | **Some effect:** "asks about real production experience", "as in a real interview at your company" | **Some effect:** "friendly but strict", "honest feedback", "a practical tip from your own work" |
| `rubric` | No effect | **Main effect:** 4 weighted criteria and score bands for the score |

Only `persona` tries to change the questions. `few_shot`, `chain_of_thought`, and `rubric` try to change the feedback and the score.

These parts are the same for all techniques (`interview_app/prompts/shared.py`):

- The start request: "greet in one short sentence, then ask the first question".
- The output format: the 5 sections and the 0/10 rule.
- The safety rules.

## Why the difference is small

1. **Most of the prompt is the same by design.** Only the short technique part changes. This keeps the comparison between techniques fair, but the replies look alike.
2. **Some differences are hidden.** `chain_of_thought` writes its reasoning in an `<analysis>` block, and the app removes this block before it shows the reply. `rubric` changes only how the model calculates the score.
3. **`gpt-4o-mini` ignores most technique instructions.** In all 60 replies of the 12-case evaluation report ([`eval_results/20261202-173740.md`](../eval_results/20261202-173740.md)):
   - `persona` never says "Alex Morgan" or "fintech", and never gives a tip from "its own work".
   - `rubric` never names its criteria in **Gaps**, but its prompt tells it to.
   - `few_shot` never reuses the questions from its examples.
   - The average reply length is similar: 85 to 120 words.
   - The average judge rating is close: 2.75 to 3.38 of 5.
4. **The questions are random.** At temperature 0.7 (the app default), all techniques often pick the same common topics, such as primary keys and JOINs.

## Test: the first question at temperature 0

Temperature controls how random the model is; 0 is the least random. The test sent the start request 2 times to each technique (Data Engineer, SQL, Middle):

| Technique | First question (both runs) |
|---|---|
| `zero_shot` | What is a primary key in SQL, and why is it important? |
| `few_shot` | What is the difference between INNER JOIN and LEFT JOIN? |
| `chain_of_thought` | What is a JOIN operation, and what types of JOIN are there? |
| `persona` | What is a JOIN operation? Give an example. |
| `rubric` | What is a JOIN operation, and what types of JOIN are there? |

Result:

- At temperature 0, **the same technique asks the same question each time**.
- **Different techniques still ask different questions**, because each technique has a different system prompt.

So you cannot make the model itself ask the same questions in all techniques. The reliable method is to put the question into the chat from the code, so that the model only gives the feedback.

## How to compare the techniques

1. **Use the evaluation command (recommended).** It puts a fixed question into the chat history, sends a fixed answer, and compares the feedback of each technique. To compare only some techniques:

   ```bash
   uv run python -m interview_app.evaluation --techniques persona few_shot
   ```

   To use your own questions and answers, add cases in `interview_app/evaluation/cases.py`.

2. **Use temperature 0 for tests in the app.** Set `TEMPERATURE = 0.0` in `interview_app/config.py`. Then the same technique repeats its questions, so you can compare runs of one technique. Set the value back to `0.7` after the test, because the evaluation also uses it.

3. **In the app, compare the feedback, not the questions.** Give the same answer to the same question, then compare **Strengths**, **Gaps**, and **Score**.

## How to make the difference bigger

- **Make the technique parts more direct.** For example, tell `persona` to give its name in the greeting, or tell `rubric` to list the score for each criterion.
- **Use a stronger model in `MODEL`.** Stronger models follow persona and rubric instructions better, but they cost more.
