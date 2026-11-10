# p4 — Stability and a release gate

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

`--repeat 5` plus `p4/gate.py`, which reads `results.json`, reports per-case stability and sets
the exit code: 0 pass, 1 below the pass-rate threshold, 2 run invalid (no valid rows, or too many
errors). Errors are not counted as failures, and a run with too many of them is not allowed to pass.
`p4/fixtures/` holds small result files for checking the gate itself.

- v1 25/30 (the same case failed 5/5), v2 30/30, v3 30/30. No flaky cases.
- Latency for identical calls ranged from 0.79 s to 2.8 s, so a single-run latency assertion is
  not a usable gate.
- 30 passes out of 30 bounds the failure rate at roughly 10% (rule of three), not 0%.
