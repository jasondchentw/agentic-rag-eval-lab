# p1 — Retrieval A/B and a held-out set

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Two retrievers as Python providers, deterministic `equals` assertions.

| Question set | v1 BM25 | v2 rewrite + BM25 |
|---|---|---|
| Dev (6) | 4/6 | 6/6 |
| Held-out (4) | 1/4 | 1/4 |

v2's rewrite table was written while looking at the dev questions. The real defect (lexical
retrieval misses synonyms) was untouched. p8 picks it up.
