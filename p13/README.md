# p13 — How often does the deliberation leak, and what stops it?

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

p12 found the model's deliberation inside customer-facing answers, but from 3 cases in 144 and
with checks written afterwards. Here all three checks are fixed before the run and every question
runs ten times, 240 outputs per variant. Retrieval and the three-article prompt are p12's.

- **Control**: p12's prompt, unchanged.
- **Prompt fix**: one added line, "Output only the final answer for the customer. Do not write
  out your reasoning or your corrections."
- **Guard**: prompt unchanged. Code inspects the output before returning it; if it contains
  English beyond the product names or Simplified characters, it asks once more, and if the second
  output is also dirty it returns the refusal sentence.

Checks: `decision` (p12's answer-and-citation check), `language` (the same rule the guard uses)
and `singleParagraph` (no line breaks, which is independent of the guard).

| Variant | Deliberation in the delivered output | Answer and citation correct | No-answer declined | Model calls |
|---|---|---|---|---|
| Control | 2/240 | 224/240 | 60/60 | 240 |
| Prompt fix | 6/240 | 225/240 | 60/60 | 240 |
| Guard | 0/240 (4 blocked) | 225/240 | 60/60 | 244 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/p13-leaks-en-dark.svg">
  <img alt="Grid of 720 runs: 24 questions by 30 runs. Twelve runs leaked the model's deliberation, all on three questions: 6 of 30 for the laptop repair question and 3 of 30 each for two others." src="../docs/p13-leaks-en-light.svg" width="760">
</picture>

- The prompt fix did not work. Six against two is not a significant increase (Fisher exact
  p = 0.29), but it is not a fix either, and several leaked passages quote the new line while
  breaking it.
- The guard did. Four first outputs were blocked: three came back clean on the retry and one was
  replaced by the refusal sentence. The cost was four extra calls in 240 and one lost answer.
- The guard's 0 on `language` proves nothing, because the guard and that check are the same rule.
  `singleParagraph` is the check that could have exposed a leak the guard cannot see, such as
  deliberation written in Chinese. It found none in 240 outputs, so under about 1.3% by the rule
  of three, and flagged only two answers that put the citation on a line of its own.
- An overall rate hides where it happens. All 12 leaked first outputs (control, prompt fix and the
  guard's blocked ones) came from 3 of the 24 questions, each one where the article answers only
  part of the question: 6 of 20 runs for "can it be repaired for free" with the unchanged prompt,
  and 3 of 10 each for two other questions with the prompt fix. The other 21 questions leaked in
  none of 630 outputs. The leaked text shows the model weighing a partial answer against the
  instruction to reply with the exact refusal sentence.
- All eight leaked outputs that were delivered were scored correct by the answer-and-citation
  check, as in p12.
- **Caveats:** one model, one prompt, 24 questions. The rate depends on how many partly
  answerable questions the set contains, so 0.8% is not a product-level figure. The guard only
  knows English and a short list of Simplified characters. Flagged and blocked outputs are printed
  in full in `summary_output.txt`.
