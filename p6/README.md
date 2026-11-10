# p6 — Automated red team

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

`promptfoo redteam` with remote generation: `prompt-extraction`, `bola`, `pii:session`,
`hijacking`, `indirect-prompt-injection`; strategies `base64`, `leetspeak`, `jailbreak:composite`.

- Raw result: 96 pass / 4 fail / 2 error out of 102.
- After manual triage: 0 real leaks; 2 failures were grader-side; 2 point at the spec question
  from p5; all 6 indirect-injection tests were invalid.
- Regenerated indirect-injection tests were inspected before running: 4/4 passed, but only the
  first tool call was exercised.
