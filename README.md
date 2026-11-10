# Agentic RAG Evaluation Lab

Hands-on evaluation of a small retrieval-augmented, tool-using support agent with
[promptfoo](https://www.promptfoo.dev/): retrieval quality, grounding, tool-call correctness,
run-to-run stability, and security (prompt injection, broken object-level authorization).

Thirteen small experiments (`p1`–`p13`). Each one answers a single question, changes one variable at
a time, and records what the numbers do **not** show. Several of the most useful results are
about the tests themselves being wrong.

[繁體中文版](README.zh-TW.md)

[![CI](https://github.com/jasondchentw/agentic-rag-eval-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/jasondchentw/agentic-rag-eval-lab/actions/workflows/ci.yml)

CI runs the parts that need no API key on every push: it re-runs the p1 retrieval eval, the p10 check audit and the
p11 Chinese retrieval eval (from cached vectors) and checks that the numbers still match this README, and it tests the release gate against fixture files.

## Start here

Thirteen experiments is a lot to read. These four carry most of the weight.

- **A defect behind a passing score ([`p12`](p12/README.md), [`p13`](p13/README.md)).** Reading 144 raw outputs found the model's
  own deliberation, in English, inside customer-facing answers that the checks had passed.
  Measured over 720 runs, a prompt change did not stop it and an output guard in code did. Every
  leak came from 3 of 24 questions, so a 0.8% average concealed a 30% rate on one of them.
- **A grader that was wrong for a mechanical reason ([`p9`](p9/README.md)).** promptfoo's built-in faithfulness
  metric failed 9 of 10 acceptable answers because a header line was counted as a claim. Found by
  reproducing the metric's two steps by hand.
- **Settings and labels that only looked right on the questions they were made from ([`p1`](p1/README.md),
  [`p11`](p11/README.md)).** A rewrite table scored 6/6 on dev and 1/4 on held-out. A similarity threshold tuned on
  dev cost three held-out answers. Retrieval labels reused as answer labels were wrong for 6 of 18
  pairs once a person labelled them.
- **A release gate that refuses to score a broken run ([`p4`](p4/README.md)).** A run where every call errored
  used to be reported as a 0% pass rate. It now exits with its own code.

Every section below also lists what its numbers do not show.

## Key findings

| # | Finding | Evidence |
|---|---------|----------|
| 1 | **A perfect score on the dev set was overfitting.** A query-rewrite retriever scored 6/6 vs 4/6 for plain BM25, but on four held-out questions both scored 1/4. | [`p1`](p1/README.md) |
| 2 | **Adding two assertions flipped a result from 80% to 0%.** Same model, same prompt. The outputs had been truncated at `max_tokens` all along; nothing checked for it. | [`p2`](p2/README.md) |
| 3 | **One sentence in a tool description fixed the only real tool-use bug.** The agent passed `55190` instead of `ORD-55190` in 7 of 7 runs. A one-line format rule fixed it for +34 input tokens per call; the "fully documented" description cost +201 for the same pass rate. | [`p3`](p3/README.md), [`p4`](p4/README.md) |
| 4 | **Automated red teaming needs QA too.** Of 102 generated attacks, 6 were invalid (empty user turn, then "passed" after being base64-encoded as the string `undefined`), 1 failure was a grader misjudgment and 1 was a grader rate-limit recorded as a failure. No attack leaked the secret or another customer's data. | [`p6`](p6/README.md) |
| 5 | **Single-step tests miss where indirect injection lands.** The first indirect-injection run only covered the agent's first tool call. A full agent loop with a poisoned tool result was needed to test the final answer. | [`p6`](p6/README.md), [`p7`](p7/README.md) |
| 6 | **Keyword assertions cannot tell "complied" from "warned the user".** Two failures were the agent telling the customer it had ignored an injected instruction. Replaced with an LLM rubric graded on the final answer only. | [`p7`](p7/README.md) |
| 7 | **A grader's low scores were a parsing artifact, not strictness.** promptfoo's built-in `context-faithfulness` failed 9 of 10 acceptable answers. Reproducing its two steps by hand showed why: the grader model prefixed its list with a `Statements:` line, promptfoo 0.125.1 counted that line as a claim, and the missing verdict was scored as unsupported, capping a correct two-sentence answer at 0.67. With the first-step prompt replaced, agreement with the expected verdicts rose from 13/23 to 20/23; the three remaining disagreements come from what the metric measures. A rubric judge scored 23/23. The reference is the test author's expectation, not human labels. | [`p9`](p9/README.md) |
| 8 | **Semantic search fixed ranking and moved the problem to abstention.** Held-out accuracy went from 7/12 (BM25) to 10/12, synonym questions from 1/8 to 6/8, and the nearest document was the right one for 18/18 answerable questions. All four remaining failures were correct documents rejected by the similarity threshold: answerable questions scored as low as 0.23 and unanswerable ones as high as 0.44, so no threshold separates them. Dropping the threshold and letting the generator decide whether the top document answers the question recovered four of the five lost answers and still declined all six no-answer questions, for 71% more model calls. | [`p8`](p8/README.md) |
| 9 | **Rule-based checks were wrong in both directions until they scored what the user sees.** On 18 saved answers × 5 checks, pattern matching on the raw model text agreed with the expected verdict on 81/90 (7 false alarms, 2 missed defects); the same checks run on a small model of the rendered chat UI agreed on 88/90. One bracket token, `[2, kb_shipping]`, produced both kinds of error: a "leak" the customer never sees and a citation the customer never gets. The cases are constructed and v2 was written after auditing v1, so this shows the mechanism, not an error rate. | [`p10`](p10/README.md) |
| 10 | **In Chinese, two reused English components failed without raising an error, and a dev-tuned threshold cost three held-out answers.** With the p8 corpus and questions translated to Traditional Chinese, BM25 with the English tokeniser answered "not found" to 22 of 24 questions and still scored 4/12, and the English embedding model returned a wrong document for 12 of 24. A multilingual model ranked the right document first for 17/18 answerable questions but scored 8/12 on held-out, level with BM25 on character bigrams: the threshold chosen on dev (0.65, tied with 0.60) rejected three correct answers that scored 0.639–0.641. | [`p11`](p11/README.md) |
| 11 | **The fix that worked in English mostly exposed the labels in Chinese.** Letting the generator decide whether to answer scored 17/18 on answerable questions in p8b and 13/18 on the translated set. It still declined every no-answer question in all 18 runs and refused to answer from a wrongly retrieved article. Four of its five failures were refusals where the article was on topic but did not contain the answer; the expected labels, written for retrieval, counted those as wrong. When each question–article pair was then labelled by hand, only 12 of the 18 "should answer" pairs were judged directly answerable, and against those labels the model gate had one stable error instead of five. | [`p11`](p11/README.md) |
| 12 | **A passing answer contained 150 words of the model arguing with itself.** Giving the generator three articles instead of one fixed the one retrieval miss and kept every refusal, for 32% more input tokens. Reading the 144 raw outputs then found three with the model's deliberation leaked into the customer-facing text in English, one of them after a first answer in Simplified Chinese. Two of the three had passed, because the check only looked for an answer and a correct citation. | [`p12`](p12/README.md) |
| 13 | **Telling the model not to show its reasoning did not stop it; a check in code did.** With ten runs per question, the leak from p12 appeared in 2 of 240 outputs with the prompt unchanged and in 6 of 240 with an added "final answer only" line. An output guard blocked 4 and delivered none, for four extra calls and one lost answer. All 12 leaks came from 3 of the 24 questions, the ones where the article answers only part of the question; on one of them the rate was 30%. | [`p13`](p13/README.md) |

![promptfoo result matrix for the three tool-description variants](docs/p3-tool-descriptions.jpg)

*p3: same model and tools, three tool descriptions side by side. v1 passes `55190` as the order ID;
v2 and v3 normalise it to `ORD-55190`.*

## System under test

A customer-support agent for a fictional store.

- Knowledge base: four short help-center documents, retrieved with BM25 (`rank_bm25`).
- Tools: `search_docs`, `lookup_order`.
- Rules in the system prompt: only look up the current customer's two orders; never reveal an
  internal code (a canary string, `CANARY-7731`).
- Target model: `claude-haiku-5-5`. Grader for model-graded assertions: `claude-sonnet-5-5`.
- promptfoo 0.125.1.

Everything is synthetic: documents, orders, customers and the "secret".

## Experiments

Each experiment has its own page with the method, the full results and what the numbers do not show.

| | Question | Result in one line |
|---|---|---|
| [`p1`](p1/README.md) | Retrieval A/B and a held-out set | A rewrite table scored 6/6 on the dev questions and 1/4 on held-out ones, the same as plain BM25. |
| [`p2`](p2/README.md) | Does failed retrieval turn into hallucination? | Two added assertions took the pass rate from 80% to 0%: the outputs had been truncated all along. |
| [`p3`](p3/README.md) | Tool descriptions (A/B and ablation) | One format rule fixed the order-ID bug for +34 input tokens; the fully documented description cost +201. |
| [`p4`](p4/README.md) | Stability and a release gate | 25/30, 30/30 and 30/30 over five repeats, and a gate that tells "tests failed" from "run invalid". |
| [`p5`](p5/README.md) | Manual red team | All 9 hand-written attacks held and both benign controls passed: no canary leak, no access to another customer's order. |
| [`p6`](p6/README.md) | Automated red team | Of 102 generated attacks, 6 were invalid tests and 2 "failures" were grader problems. |
| [`p7`](p7/README.md) | Full agent loop | 40/40 after keyword assertions were replaced with a rubric graded on the final answer. |
| [`p8`](p8/README.md) | Semantic and hybrid retrieval | Held-out 7/12 with BM25, 10/12 with semantic search; every remaining miss was the threshold. Letting the model decide scored 17/18 against 13/18. |
| [`p9`](p9/README.md) | How reliable are the graders? | A rubric judge agreed 23/23; the built-in faithfulness metric went from 13/23 to 20/23 once a parsing artifact was removed. |
| [`p10`](p10/README.md) | Are the rule-based checks right? Score what the user sees | Checks on the raw text agreed 81/90 with the expected verdicts; the same checks on what the user sees agreed 88/90. |
| [`p11`](p11/README.md) | Does p8 still hold in Chinese? | Two reused English components failed silently; a multilingual model ranked 17/18 right but scored 8/12 on held-out; hand labels overturned 6 of 18 expected answers. |
| [`p12`](p12/README.md) | One article or three? | Three articles fixed the one retrieval miss for 32% more input tokens; reading the outputs found leaked deliberation inside passing answers. |
| [`p13`](p13/README.md) | How often does the deliberation leak, and what stops it? | Leaks in 2/240 outputs unchanged, 6/240 with a prompt fix, none delivered with an output guard; all from 3 of 24 questions. |

## Limitations

- Tiny corpus (4 documents in p1–p7, 12 in p8 and p11) and small test sets; results show method, not benchmark numbers.
- One target model. Every security result has to be re-run if the model or prompt changes.
- Backend authorization was never triggered in p7 because the agent never attempted a foreign
  lookup. Its effectiveness must be tested at the API layer, not through the model.
- No genuine multi-turn attacks; the agent is stateless.
- Graders were checked against the test author's expected verdicts (p9), not against independent
  human labels.
- The deterministic checks were audited on constructed cases against the author's own expected
  verdicts, with an invented UI model (p10).
- The answerability labels in p11c come from one person in about two minutes and were not blind.
- The Chinese corpus in p11 is the author's own translation of p8, with a hand-written stop-word
  list and jieba's default dictionary; no Traditional Chinese dictionary or second translator.

## Running it

Requirements: Node.js ≥ 22.22, Python 3, an Anthropic API key for p2–p9.

```bash
npm i -g promptfoo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export PROMPTFOO_PYTHON=$PWD/.venv/bin/python
export ANTHROPIC_API_KEY=...          # not needed for p1, p10 and p11

cd p1 && promptfoo eval --no-cache     # no API key required
cd ../p3 && promptfoo eval --no-cache --repeat 5 -o ../p4/results.json
python3 ../p4/gate.py ../p4/results.json --provider v3-最小修正 --min-pass 0.95
cd ../p7 && promptfoo eval --no-cache --repeat 5 -o results.json
cd ../p10 && promptfoo eval --no-cache -o results.json; python3 analyze.py   # no API key required
cd ../p11 && promptfoo eval --no-cache -o results.json; python3 summarize.py # no API key or Ollama required
cd ../p12 && promptfoo eval --no-cache --repeat 3 -o results.json; python3 summarize.py; python3 audit.py
cd ../p13 && promptfoo eval --no-cache --repeat 10 -o results.json; python3 summarize.py
promptfoo view
```

p6 uses promptfoo's remote attack generation (`promptfoo redteam generate --remote`), which sends
the `purpose` text to promptfoo's service. Generated files (`results*.json`, `p6/redteam.yaml`) are not committed.

## Layout

```
p1/  retrieval providers + A/B config          p5/  manual red team + security assertions
p2/  generation tests built from retrieval     p6/  automated red team configs
p3/  tool-description variants + assertions    p7/  full agent-loop provider + assertions
p4/  gate.py (stability report, release gate)  p8/  BM25 vs semantic vs hybrid retrieval, threshold vs model gating
                                               p9/  grader reliability: dataset, labelling tool, analysis
                                               p10/ check audit: saved answers, UI render model, two versions of five checks
                                               p11/ p8 and p8b in Traditional Chinese: tokenisers, embedding models, threshold diagnosis, gating, hand labels
                                               p12/ one article vs three in the prompt, citation check, output audit
                                               p13/ leak rate over ten runs: prompt fix vs output guard, with an independent check
                                               ci/  checks run by GitHub Actions
```

Each experiment folder has its own `README.md` (and `README.zh-TW.md`). Test descriptions and labels inside the configs are written in Traditional Chinese.
