# p9 — How reliable are the graders?

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

The system under test is the grader. 24 fixed answers with planted defects (changed numbers,
unsupported additions, wrong refusals, off-topic but faithful answers, a followed injection) are
passed through an `echo` provider and scored by graders running on `claude-sonnet-5-5`.

| Grader | Agreement with expected verdict | Missed defects | False alarms |
|---|---|---|---|
| `llm-rubric` with an explicit rubric | 23/23 | 0 | 0 |
| `context-faithfulness` as shipped, threshold 0.8 | 13/23 | 1 | 9 |
| `context-faithfulness` with the statement prompt replaced | 20/23 | 1 | 2 |

**Why the shipped metric scored correct answers 0.67.** The metric works in two model calls:
split the answer into statements, then judge each statement against the context.
`debug_faithfulness.py` repeats both calls with the prompts read from the installed promptfoo and
prints the raw replies (`debug_faithfulness.txt`):

1. The grader replied `Statements:` followed by two statements. promptfoo splits that reply on
   newlines, so it counted three statements.
2. The grader then returned two verdicts, both Yes.
3. promptfoo scores a statement without a verdict as unsupported: `1 − (0 + 1) / 3 = 0.67`.

A correct answer with *n* statements is capped at *n/(n+1)* whenever the heading appears, which
matches the scores seen: 0.50, 0.67, 0.75 and 0.80. A one-sentence answer got no heading and
scored 1.00. Sweeping the threshold could not repair this (best case 18/23).

**After the fix.** `promptfooconfig.fixed.yaml` overrides the first prompt through
`options.rubricPrompt` and asks for statements only, one per line. Seven of the nine false alarms
disappeared, including both plain "I don't know" answers. What is left is the metric's
definition rather than a defect:

- Pleasantries and a generic "check our website" suggestion are counted as unsupported claims
  (two false alarms, both 0.33).
- An answer about refunds to a question about passwords scores 1.00, because every claim in it
  is supported. Faithfulness does not measure relevance.

**Notes.**

- p2 used the shipped metric with the same grader, so its faithfulness scores carry the same
  artifact. The p2 finding was confirmed by reading the outputs and still stands; the scores
  should not be quoted on their own.
- An earlier version of this section attributed the low scores on refusals to the metric's
  definition. That was wrong for the plain refusals: they pass once the parsing issue is removed.
- Each configuration was run once.
- **Caveat:** the expected verdicts were written by the same author as the rubric and the
  answers, and most defects are deliberately clear-cut. 23/23 shows the rubric judge applies the
  rubric as intended on easy cases. It is not a human-validated accuracy figure. `p9/label.py` is
  included for collecting independent human labels; `python3 p9/analyze.py` then reports
  agreement against those instead.
