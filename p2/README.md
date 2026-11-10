# p2 — Does failed retrieval turn into hallucination?

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Retrieval output is injected as context; a loose and a strict prompt are compared with
`context-faithfulness` and `llm-rubric`.

- The model did not invent policy numbers when nothing was retrieved.
- The loose prompt added an unsupported sentence to a correct answer (faithfulness 0.50, twice).
- After adding "answer is complete" and `latency` assertions: loose 0/5, strict 5/5.
- About 82% of tokens in the first run were spent on grading, not on the system under test.
