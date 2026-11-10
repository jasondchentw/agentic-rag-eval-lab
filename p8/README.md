# p8 — Semantic and hybrid retrieval

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Follow-up to p1 on a larger corpus (12 documents) with 24 questions: 12 dev and 12 held-out,
each with exact, synonym, colloquial and no-answer cases. Embeddings come from a local
`all-minilm` model through Ollama; vectors are cached in `embeddings_cache.json`, so the eval
re-runs without Ollama. The similarity threshold is chosen on the dev questions only
(`tune_threshold.py`).

| Retriever | Dev | Held-out | Held-out synonym | Held-out no-answer |
|---|---|---|---|---|
| BM25 | 6/12 | 7/12 | 1/4 | 2/3 |
| Semantic, threshold 0.45 | 10/12 | 10/12 | 3/4 | 3/3 |
| Hybrid (RRF), threshold 0.25 | 10/12 | 9/12 | 3/4 | 1/3 |

- The dev-tuned threshold held up on held-out questions (10/12 on both), unlike the hand-written
  rewrite table in p1.
- Semantic ranking was right for every answerable question. Its four failures were all the
  threshold rejecting the correct document.
- The threshold sits in a narrow gap: the highest no-answer question scored 0.444 and the nearest
  answerable ones 0.464 and 0.473. A small change in wording could flip either.
- Hybrid search was not better here. Tuning pushed its threshold down to recover low-similarity
  answers, and it then returned a document for 2 of 3 held-out no-answer questions
  ("do you ship to Japan" → the shipping article). With 12 questions, a one-question difference
  between semantic and hybrid is not meaningful.
- Deciding "is this document actually an answer" is a poor fit for a similarity cutoff, which the
  second part tests directly.

**p8b — who decides whether to answer?** Same retrieval, same 24 questions, with generation
added (`rag_answer.py`). "Threshold gate" abstains below 0.45 without calling the model; "model
gate" always passes the top document to the model, which must either answer or reply with a
fixed "I don't know" sentence. Each question runs three times and counts only if all three
runs are right.

| Gate | Answerable (18) | No-answer (6) | Held-out (12) | Model calls |
|---|---|---|---|---|
| Similarity threshold | 13/18 | 6/6 | 10/12 | 42 |
| Model | 17/18 | 6/6 | 12/12 | 72 |

- The model declined every no-answer question in every run, including "do you ship to Japan"
  with the shipping article in front of it.
- It answered four questions the threshold had thrown away (similarity 0.23–0.33).
- The one question it never answered, "when will my package arrive", is arguably the expected
  label being wrong: the document says when orders ship, not when they arrive.
- The pass/fail check is coarse. "How do I close my profile" counts as answered, but all three
  answers say the document does not give the steps and then quote what it does say.
- The first run of this experiment was discarded. With `max_tokens` at 200, four responses came
  back with no text at all, and the check counted an empty string as "answered" because it did
  not contain the refusal sentence. Empty output is now an error in the provider and a failure
  in the assertion.
- One model, one strict prompt, one document per question. A looser prompt (see p2) or several
  retrieved documents may behave differently.
