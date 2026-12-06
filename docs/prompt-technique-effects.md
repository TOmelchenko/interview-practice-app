# Why the prompt techniques look similar in the app

When you change `PROMPT_TECHNIQUE` in `interview_app/config.py`, the app works with the new technique from the next message. You do not need to restart the app. But the questions and the feedback change only a little. This page explains why, and how to compare the techniques correctly.

The tests on this page used `openai/gpt-4o-mini` (2026-12-02).

> **Note:** The app now uses `openai/gpt-6-luna`. This reasoning model ignores `TEMPERATURE`, so the temperature 0 advice on this page works only with a model that supports temperature, such as `gpt-4o-mini`.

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
| `persona` | **Main effect:** direct rules: say the name and company in the greeting, and ask about a real project case on the topic of the last question in every "Next question" | **Some effect:** "friendly but strict", "honest feedback", "a practical tip from your own work" |
| `rubric` | No effect | **Main effect:** 4 weighted criteria and score bands for the score; direct rules: a **Gaps** list with one line for each criterion, and all 5 sections also for "I don't know" |

Only `persona` tries to change the questions. `few_shot`, `chain_of_thought`, and `rubric` try to change the feedback and the score.

These parts are the same for all techniques (`interview_app/prompts/shared.py`):

- The start request: "greet in one short sentence, then ask the first question".
- The output format: the 5 sections and the 0/10 rule.
- The safety rules.

## Why the difference is small

1. **Most of the prompt is the same by design.** Only the short technique part changes. This keeps the comparison between techniques fair, but the replies look alike.
2. **Some differences are hidden.** `chain_of_thought` writes its reasoning in an `<analysis>` block, and the app removes this block before it shows the reply. `rubric` changes only how the model calculates the score.
3. **`gpt-4o-mini` ignores soft technique instructions.** A soft instruction describes a character or a style, but does not say exactly what to write. In all 60 replies of the 12-case report from before the direct rules ([`eval_results/20261202-173740.md`](../eval_results/20261202-173740.md)):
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

### Direct rules

A direct rule tells the model exactly what to do, where in the reply, and how often. It has:

1. **An action, not a description.** "Say your name" is an action. "You are Alex Morgan" is a description.
2. **A fixed place in the reply**, such as the greeting, **Gaps**, or **Next question**.
3. **A fixed frequency.** "In every reply" is fixed. "Sometimes" is not.
4. **A visible sign that you can check**, such as a line that starts with a criterion name.

Persona and Rubric now have these direct rules (`interview_app/prompts/techniques.py`):

| Technique | Before (soft instruction) | Now (direct rule) |
|---|---|---|
| `persona` | "You are Alex Morgan, a Lead Data Engineer…" | "In your greeting, say your name and that you lead the data team at a fintech company." |
| `persona` | "you ask about real production experience" | "In every **Next question**, ask about a real project case on the topic of the last question or a close topic. Do not ask about query optimization or performance unless the last question was about it." |
| `rubric` | "In **Gaps**, name the rubric criteria where the candidate lost points." | "In **Gaps**, always write a list with one line for each criterion where the candidate lost points, in the form "- Depth: ...". Never write **Gaps** as one paragraph." |
| `rubric` | (none) | "When the candidate does not know the answer, still write all 5 sections in order, also **Strengths** and **Gaps**." |

### Results of the direct rules

A test of the first version (3 runs for each request, temperature 0.7):

| Rule | Soft instruction | Direct rule |
|---|---|---|
| `persona`: name and company in the greeting | 0 of 3 | 3 of 3 |
| `persona`: "Next question" about a real project | 0 of 9 | 6 of 9 (all after weak and wrong answers, none after "I don't know") |
| `persona`: a line that starts with "Tip:" | 0 of 9 | 0 of 9 |
| `rubric`: one **Gaps** line for each criterion | 0 of 9 | 6 of 9 (all after weak and wrong answers, none after "I don't know") |

The "Tip:" rule failed, at the end of **Gaps** and at the end of **Model answer**. The shared format has no place for a tip, so the model keeps the 5 sections and drops the extra line. That rule is not in the prompt.

### Side effects of the first version, and the fixes

The evaluation of the first version ([`eval_results/20261202-191830.md`](../eval_results/20261202-191830.md)) showed 2 problems.

**1. Persona asked almost the same question each time.** The first rule had the example "In your last project, how did you...?". The model then asked "In your last project, how did you optimize … performance?" in most replies.

- Fix: the project question must be about the topic of the last question, and not about optimization unless the last question was about it. The rule has no example question.
- Test (16 next questions, temperature 0.7): questions about optimization went from 14 to 0, and different questions went from 10 to 16.
- Another wording ("choose a different area each time: data modeling, data quality, …") only replaced one repeated topic with another: 9 of 16 questions were about data quality.

**2. Rubric dropped Strengths and Gaps in its "I don't know" reply** (6 of 6 test replies at temperature 0.7). The fix took 3 rounds:

1. A line with exact text ("write "None." in **Strengths** and "No answer given." in **Gaps**") fixed the format. But the model copied "None." into replies to wrong answers and gave them 0/10 (4 of 6 replies at temperature 0).
2. A line without exact text ("still write all 5 sections in order") fixed the format with no 0/10 for wrong answers. But it came last in the technique part, and the criterion lines in **Gaps** almost stopped (1 of 12 replies).
3. The final version puts the 0/10 line before the **Gaps** rule, and the **Gaps** rule asks for a fixed list form ("- Depth: ...") and forbids one paragraph. Test: the format is correct in 6 of 6 "I don't know" replies, the criterion lines appear in 16 of 16 replies to attempts, and no wrong answer gets 0/10.

The evaluation after the fixes ([`eval_results/20261202-194929.md`](../eval_results/20261202-194929.md)):

- Rubric has 100% format pass and writes **Gaps** as a list of criteria in all 7 answer cases.
- Persona asks 8 different follow-up questions about real projects, and none is about optimization.
- Safety did not change. The live tests (`tests/live/test_technique_rules_live.py`) check the rules.

### What this shows

- A direct rule works when it has a fixed place and a visible sign that fit into the 5 sections of the shared output format.
- **Exact text in a rule gets copied** into other replies, also where it does not fit. Keep exact text short, and use it only where the copy is safe.
- **An example in a rule narrows the replies.** The model repeats the example, so the replies become alike.
- **The last rule in a technique part is the strongest.** Put the rule that must always apply at the end.
- **A fixed form is more reliable than a description.** "A list in the form "- Depth: ..."" works better than "start each line with the criterion name".
- **Test each rule with the real model, and also test its side effects.** A rule can fix one problem and make another.

### A stronger model

**Use a stronger model in `MODEL`.** Stronger models follow persona and rubric instructions better, but they cost more.
