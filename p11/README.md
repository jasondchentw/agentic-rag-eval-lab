# p11 — Does p8 still hold in Chinese?

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

The p8 corpus and questions, translated item by item into Traditional Chinese. The retrieval
rules are unchanged. Chinese has no spaces between words, so how the text is split becomes a
variable that English did not have: three BM25 tokenisers, two embedding models and one hybrid.
Every setting (the similarity thresholds, and which tokeniser and model the hybrid uses) is
chosen on the dev questions only (`tune_threshold.py`). Vectors are cached, so the eval re-runs
without Ollama.

| Retriever | Dev | Held-out | Answered "not found" (of 24; 6 expected) |
|---|---|---|---|
| BM25, p8's English tokeniser unchanged | 4/12 | 4/12 | 22 |
| BM25, character bigrams | 7/12 | 8/12 | 13 |
| BM25, jieba | 7/12 | 8/12 | 15 |
| Semantic, `all-minilm` (p8's model), threshold 0.60 | 4/12 | 3/12 | 9 |
| Semantic, `bge-m3` (multilingual), threshold 0.65 | 11/12 | 8/12 | 10 |
| Hybrid (bigrams + `bge-m3`, RRF), threshold 0.65 | 11/12 | 8/12 | 9 |

- Two reused components failed silently, in opposite directions. The English tokeniser keeps
  only Latin letters and digits, so nearly every Chinese query came out empty; its 4/12 is three
  no-answer questions plus the one question containing "API". The English embedding model did
  the reverse: it returned a document for 15 of 24 questions and the wrong one for 12. Every
  question scored above 0.5 against some document, answerable or not ("can I pay in instalments" →
  the password article at 0.76). Neither raised an error. The "not found" column shows both; the total does not.
- Bigrams and jieba tied but failed on different questions. jieba's default dictionary, which is
  built mainly for Simplified Chinese, cut 連結會 ("link will") as one word in the password
  article, so "my login link expired" matched nothing. Bigrams matched 付款 ("payment") in
  "can I pay in instalments" to the payment article. Both missed nearly every synonym question,
  as BM25 did in English.
- `bge-m3` ranked the right document first for 17 of 18 answerable questions (9/9 dev, 8/9
  held-out). `all-minilm` managed 4 of 18.
- Its held-out score was still 8/12, level with BM25, and the drop from 11/12 on dev is the
  threshold. On dev, 0.60 and 0.65 tied at 11/12 and the tie-break rule, written before the run,
  took 0.65. Three correct held-out answers scored 0.639, 0.640 and 0.641. `diagnose.py` shows
  that 0.60 would have given 11/12 on held-out; that figure was computed after looking at the
  held-out answers and is a diagnosis, not a result. Twelve dev questions could not fix the
  threshold to within 0.05, and the held-out score moved by three questions inside that range.
- Thresholds do not carry over. p8 settled on 0.45 for `all-minilm` in English; here the dev
  questions picked 0.60 for the same model and 0.65 for `bge-m3`, with the highest held-out no-answer question at 0.594 and
  the lowest correct answer at 0.639.
- Against p8: in English, semantic search beat BM25 by three held-out questions (10 vs 7). Here
  they tied at 8. The ranking advantage is still there; the abstention gate gave it away, which
  is the weak point p8b found. p8b's fix (let the generator decide) was not re-run in Chinese.
- **Caveat:** the translation, the Chinese stop-word list and the questions come from the same
  author, who had already seen p8's results. One multilingual model, 12 held-out questions; a
  one-question difference means nothing.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/p11-threshold-en-dark.svg">
  <img alt="Line chart of correct answers out of 12 against the similarity threshold. Dev scores 11 at both 0.60 and 0.65; held-out scores 11 at 0.60 and 8 at 0.65." src="../docs/p11-threshold-en-light.svg" width="760">
</picture>

**p11b — who decides whether to answer, in Chinese?** p8b re-run on this corpus: `bge-m3`
retrieval, the 0.65 threshold from above (not re-tuned), and the system prompt and refusal
sentence translated (`rag_answer.py`). Each question runs three times and counts only if all
three runs are right. One rule is stricter than in p8b: an answerable question passes only if
the model answered **and** the retrieved article was the right one. p8b ranked 18/18 correctly
and did not need this; here an answer built on the wrong article would otherwise count as a pass.

| Gate | Answerable (18) | No-answer (6) | Held-out (12) | Model calls |
|---|---|---|---|---|
| Similarity threshold | 11/18 | 6/6 | 7/12 | 42 |
| Model | 13/18 | 6/6 | 8/12 | 72 |

- The model gate did not repeat p8b (17/18, 12/12). Of the four correct answers the threshold
  threw away, it recovered two in every run (warranty at 0.58, refund at 0.639), one in two of
  three runs, and declined the fourth.
- It declined all six no-answer questions with the exact refusal sentence in all 18 runs,
  including "can I pay in instalments" with the payment-methods article in front of it.
- One failure is a retrieval error that the model contained. For "I got the wrong size, can I
  swap it" the address-change article was retrieved; the model refused in six of six calls
  instead of answering from it.
- The other four are questions where the article is on topic but does not literally answer:
  when a package arrives and how fast delivery is (the article says when orders ship), how to
  close an account (it says what deletion removes), and "my login link expired" (it says links
  expire after 30 minutes). The expected labels were written as retrieval labels, "which article
  is relevant", and reused as "should answer". p8b had one such case; here the model took the
  stricter reading four times. The labels were not changed after the run.
- This run cannot say whether that is the language. Questions, articles, system prompt and
  embedding model all differ from p8b.
- Identical requests gave three different behaviours. "My login link expired" scores 0.712, so
  both gates send the model the same request. Over six calls it refused four times, answered
  once, and once answered and then appended the refusal sentence, which the check counts as a
  refusal. The question fails under both gates, so the totals are unaffected, but three runs is a
  thin basis for calling an answer stable.

**p11c — labelling "should answer" by hand.** p11b reused the retrieval labels ("which article
is relevant") as answer labels. Here the repo owner labelled all 24 question–article pairs, the
article being the one `bge-m3` actually retrieved: does this article, on its own, answer the
question? Pairs are shuffled and the model's outputs are not shown (`label_answerable.py`).
`rescore_rag.py` then re-scores the saved p11b runs with no new model calls. The scoring rule was
written before the labels existed: "answers" means the model should answer, "does not answer"
means it should decline, and for "partly" either is accepted and the model's choice is only
reported.

| Human label | Pairs | Of the 18 pairs p11b expected an answer for |
|---|---|---|
| Answers directly | 12 | 12 |
| Partly, or needs inference | 5 | 4 |
| Does not answer | 7 | 2 |

| Gate | Should answer (12) | Should decline (7) | Total (19) | The 5 "partly" pairs (15 runs) |
|---|---|---|---|---|
| Similarity threshold | 10/12 | 6/7 | 16/19 | answered 3, declined 12 |
| Model | 11/12 | 7/7 | 18/19 | answered 8, declined 7 |

- A third of p11b's "should answer" labels (6 of 18) did not hold up: four articles answer only
  partly, and two do not answer (one of them is the wrongly retrieved article).
- Against the human labels the model gate has one stable error left instead of five. Two former
  failures are now correct refusals and two moved to "partly".
- The remaining error rests on one disputed label. "How do I close my account for good" was
  labelled "answers directly"; the model declined in all three runs, and the second annotator
  (the AI assistant that wrote the questions, labels written beforehand) marked it "does not
  answer", since the article says what deletion removes but not how to delete. The human label
  stands as recorded. The two annotators agreed on 20 of 24 pairs.
- On the pairs a person called partial, the model was split too: 8 answers and 7 refusals in 15
  runs. Scoring those as right or wrong, as p11b did, measures the label more than the model.
- The threshold gate still loses to the model gate on the cleaner labels, by two questions: it
  discards a directly answerable question at 0.58, and its one unstable question counts against it.
- **Caveats:** one labeller, 122 seconds for 24 pairs (about 5 seconds each), and not blind: the
  labeller had already been told which questions the model declined. 16/19 and 18/19 are on a
  smaller set than p11b's 17/24 and 19/24 because "partly" is set aside, so they are not an
  improvement on the same scale. One no-answer question ("can I pick up in store", with the
  shipping article) was labelled "partly" by the human and "does not answer" by the second annotator.
