# Why the prompt techniques look similar in the app

When you change `PROMPT_TECHNIQUE` in `interview_app/config.py`, the app works with the new technique from the next message. You do not need to restart the app. But the questions and the feedback change only a little. This page explains why, and how to compare the techniques correctly.

The tests on this page used `openai/gpt-4o-mini` on 2026-12-02. The Chain-of-Thought test is from 2026-12-07.

## What the technique changes

The app makes 2 kinds of requests. Both use the same system prompt (the hidden instruction text that the app sends before the chat):

1. **The start request**: the greeting and the first question.
2. **Each answer**: the feedback, which ends with **Next question**. So every question after the first one is part of a feedback reply.

What each technique part tells the model (`interview_app/prompts/techniques.py`):

| Technique | Questions | Feedback and score |
|---|---|---|
| `zero_shot` | General rule: one question at a time, difficulty for the level | General rule: give feedback after each answer |
| `few_shot` | Small effect: the 2 examples end with a sample "Next question". The prompt says to copy their format, not their topics, so the model does not reuse the example questions. | **Main effect:** the 2 examples show the tone, depth, and scores to copy |
| `chain_of_thought` | No effect: the prompt says "When you only ask a question or refuse a request, do not write an analysis." | **Planned effect:** hidden reasons (key points, then compare, then score) before the feedback. **In tests, no effect:** the model does not write them. See [Chain-of-Thought has no effect](#chain-of-thought-has-no-effect). |
| `persona` | **Main effect:** direct rules: say the name and company in the greeting, and ask about a real project case on the topic of the last question in every "Next question" | **Little or no effect:** the soft instructions (see [Direct rules](#direct-rules)) "friendly but strict", "honest feedback", and "a practical tip from your own work". None of the 94 Persona replies in the evaluation reports gives a tip. |
| `rubric` | No effect | **Main effect:** 4 weighted criteria and score bands for the score; direct rules: a **Gaps** list with one line for each criterion, and all 5 sections also for "I don't know" |

Only `persona` tries to change the questions. `few_shot`, `chain_of_thought`, and `rubric` try to change the feedback and the score.

These parts are the same for all techniques (`interview_app/prompts/shared.py`):

- The start request: "Greet the candidate in one short sentence, then ask the first interview question."
- The output format: the 5 sections and the 0/10 rule.
- The safety rules.

## Why the difference is small

1. **Most of the prompt is the same by design.** Only the short technique part changes. This keeps the comparison between techniques fair, but the replies look alike.
2. **Some differences are hidden or missing.** `rubric` changes only how the model calculates the score. `chain_of_thought` must write its reasons in a hidden `<analysis>` block, but `gpt-4o-mini` does not write this block at all (see the next section).
3. **Before the direct rules, descriptions in the prompt had almost no effect.** The old report shows this ([`eval_results/20261202-173740.md`](../eval_results/20261202-173740.md)). Persona never said its name. Rubric did not write its criteria as labels in **Gaps**. The reply length and the judge rating were close for all techniques. [Direct rules](#direct-rules) shows the fix and the results.
4. **The questions are random.** At temperature 0.7 (the app default), all techniques often pick the same common topics, such as primary keys and JOINs.

## Chain-of-Thought has no effect

Chain of thought (CoT) means that the model writes its reasons before its final answer. The `chain_of_thought` technique asks for these reasons in a hidden `<analysis>` block before the feedback. The app removes the block before it shows the reply.

### Test: does the model write the analysis?

The test sent the 7 answer cases of the evaluation 3 times to `chain_of_thought` and 3 times to `zero_shot` (`gpt-4o-mini`, temperature 0.7, 2026-12-07, no judge model):

| Technique | Replies with an `<analysis>` block | Avg output tokens |
|---|---|---|
| `chain_of_thought` | 0 of 21 | 180 |
| `zero_shot` | 0 of 21 | 166 |

Result:

- `gpt-4o-mini` never writes the analysis. All 21 `chain_of_thought` replies start with **Strengths**. No reply has the word "analysis".
- The scores are almost the same. For example, the wrong JOIN answer gets 4 or 5 of 10 with both techniques. The expected score is 1 to 3.
- So the `chain_of_thought` row in the comparison shows a longer zero-shot prompt, not a Chain-of-Thought.

The token data of the 2026-12-02 report ([`eval_results/20261202-194929.md`](../eval_results/20261202-194929.md)) agree. For each case, `chain_of_thought` used more tokens than `zero_shot`:

| Case type | Extra tokens | Cause |
|---|---|---|
| Refusal (4 cases) | 83 to 96, average 91 | The longer system prompt. The prompt tells the model to write no analysis here. |
| Answer (7 cases) | 71 to 134, average 108 | The longer system prompt, and about 17 tokens of longer feedback |

### Why the model does not write it

This is a guess. It is not tested. 2 later instructions probably win over the analysis instruction:

1. The shared output format comes after the technique part. It says "reply in exactly this format", and the format starts with **Strengths**.
2. The user message repeats "reply in the output format" for each answer.

This agrees with a finding later on this page (see [What this shows](#what-this-shows)): the last rule is the strongest.

### Why a working Chain-of-Thought adds little

Even if the model writes the analysis, the gain is small:

- The model writes text in order. Each new word depends on the text before it.
- The output format puts **Strengths**, **Gaps**, and **Model answer** before **Score**. So the model already writes visible reasons before the score.
- The analysis adds only 1 new step: a list of the ideal key points before the judgment. In the format, **Model answer** comes after **Gaps**.
- The chat history does not replace CoT. It gives the earlier questions and answers, but no reasons about the new answer.

### How to see the analysis in the evaluation

The evaluation report has an **Analysis block** column. It shows how many answer cases have an `<analysis>` block, and the average block length in words. Each response line shows "analysis N words" when the block exists.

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

An instruction without all 4 parts is a soft instruction, such as "You are Alex Morgan".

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
- **The last rule in a technique part is the strongest.** Put the rule that must always apply at the end. This is not fully proven: round 3 of the Rubric fix changed the order and the form of the **Gaps** rule at the same time.
- **A fixed form is more reliable than a description.** "A list in the form "- Depth: ..."" works better than "start each line with the criterion name".
- **Test each rule with the real model, and also test its side effects.** A rule can fix one problem and make another.

### A stronger model

**Use a stronger model in `MODEL`.** Stronger models follow persona and rubric instructions better, but they cost more.
