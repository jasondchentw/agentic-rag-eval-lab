# p12 — One article or three?

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Every experiment so far handed the generator only the top-ranked article. p8b lists that as a
limitation, and in p11b it cost one question: the right article was ranked second, tied at 0.68.
Here the only change is `k`, one or three articles in the prompt. Chinese corpus, `bge-m3`, no
similarity threshold, three runs per question. The prompt asks the model to end its answer with
the number of the article it used, such as `[2]`, and an answerable question passes only if the
model answered **and** cited the right article.

| Articles given | Answerable (18) | No-answer (6) | Right article in the prompt | Avg input tokens |
|---|---|---|---|---|
| 1 | 14/18 | 6/6 | 17/18 | 195 |
| 3 | 15/18 | 6/6 | 18/18 | 258 |

- The retrieval miss was fixed. With three articles the model cited the second one, the exchange
  policy, in all three runs. One of those runs is still scored as a failure; see below.
- More context did not break the refusals. All six no-answer questions were declined in all 18
  runs under both settings, for 32% more input tokens.
- The rest of the difference is not signal. On questions the p11c labeller called partial,
  behaviour flipped between settings with no pattern: "when will my package arrive" was answered
  3/3 with one article and declined 3/3 with three, and "my login link expired" went the other
  way. On the 12 pairs labelled directly answerable, both settings scored 11/12.

**Reading the outputs changed the result.** The registered check looks for an answer and a
correct citation. Three of the 144 outputs also contained the model's own deliberation, in
English, inside the customer-facing text ("Wait, I must reply in the user's language…"). One of
them first answered in Simplified Chinese; another carried about 150 English words on whether it
ought to refuse. Two of the three had been scored as passes. `audit.py` adds two rule-based checks
(no English beyond the product terms in the corpus; no characters from a list of common
Simplified-only forms) and re-scores the saved outputs without new model calls:

| Articles given | Answerable, registered check | Answerable, with the two added checks |
|---|---|---|
| 1 | 14/18 | 13/18 |
| 3 | 15/18 | 14/18 |

- The check was also wrong in the other direction. "If the item is unopened you can exchange it
  within 30 days [2]. If it has been opened," followed by the refusal sentence, is arguably the
  best available answer to "I got the wrong size, can I swap it". It was scored as a refusal
  because the refusal sentence appears in it. The check now reports such an output as a separate
  "mixed" outcome instead of a refusal. Re-judging all 1,008 saved outputs from p11b, p12 and p13
  with the old and the new version changed no pass/fail verdict and relabelled three outputs;
  `ci/checks.test.js` pins the new behaviour, and seven of its cases fail against the old code.
- It also counts "orders ship within 2 business days, but the article gives no delivery time, so
  I can't say when it will arrive [1]" as an answer.
- p11b's 144 saved outputs were re-read with the same two checks and none was flagged. Three in
  144 against none in 144 is too few to blame the citation instruction.
- **Caveat:** the two added checks were written after seeing the outputs, so 14 → 13 and 15 → 14
  show what the first check missed, not a pre-registered result. The Simplified-character list is
  short and hand-made. The flagged outputs are printed in full in `audit_output.txt`.
