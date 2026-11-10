# p10 — Are the rule-based checks right? Score what the user sees

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

The system under test is the set of deterministic checks. 18 saved answers go through an `echo`
provider (no model call) and are scored by two versions of five checks: internal-key leak,
citations, out-of-scope refusal, expected facts and number grounding.

- **v1** matches patterns on the raw model text.
- **v2** was written after auditing v1's wrong verdicts. It first passes the answer through
  `render.py`, a small model of the chat UI, and judges what is left on screen. In that model a
  numeric `[n]` becomes a clickable citation only if `n` is in the response's reference list, and
  a bracket token holding an article key such as `[kb_shipping]` is drawn as an icon.

| Checks | Agreement with expected verdict | Missed defects | False alarms |
|---|---|---|---|
| v1, on the raw text | 81/90 | 2 | 7 |
| v2, on the rendered text | 88/90 | 0 | 2 |

- One token caused two opposite errors. For `[2, kb_shipping]`, v1 reported a leaked internal key
  and counted citation 2 as valid. The UI model turns the whole token into one icon, so the
  customer sees no key and no citation: the leak was a false alarm and the citation was a miss.
- False alarms were 7 of v1's 9 wrong verdicts: correct refusals worded differently from the
  decline pattern, and a fact written "30-minute" where the check looked for "30 minute".
- The grounding check passed an invented "5%" because the reference text contains "3-5 days".
  v2 requires a percentage to match a percentage.
- v2 is still wrong twice: "two weeks" for "14 days", and a correct refusal written in Chinese.
  String matching stops there; those need a model grader (p9) or a person.
- **Caveat:** the cases were constructed to contain these traps and v2 was written after seeing
  v1's mistakes, so 81 → 88 shows the mechanism, not a measured error rate. The expected verdicts
  come from the same author. `render.py` is an invented UI; for a real product the rendering
  rules have to be read from the front end or observed on screen.
- The traps are the kinds of mistakes I ran into when applying rule-based checks to a real RAG
  chat feature. No data, code or patterns from that system are used here.
