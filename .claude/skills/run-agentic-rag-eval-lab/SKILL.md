---
name: run-agentic-rag-eval-lab
description: Run the lab's keyless checks and experiments (p1, p10, p11) and try to break them. Use to check that a change to a retriever, a check function, a summary script or a README number really holds, before calling it done.
---

# Run and verify the eval lab

There is no app to start. "Running" here means running an experiment and seeing that its numbers still match what
the README says. Everything below is keyless: no model is called and nothing costs money.

## 1. Set up (once)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
npm install -g promptfoo@0.125.1        # the version CI uses; the README numbers were produced with it
```

## 2. Run every keyless check

```bash
python3 .claude/hooks/check_before_stop.py --all
```

It runs the ten CI steps, about 15 seconds, and prints one line per step. It removes API keys from the environment
first, and sends promptfoo's results and database to a temp folder, so `pN/results.json` and `~/.promptfoo` are not
touched. `exit 100` on the three eval steps is expected: p1, p10 and p11 have failing tests by design, and the step
after each one compares the counts with the README.

## 3. Look at the experiment you changed

Run the experiment's own summary and read it, not only the pass or fail line:

```bash
export PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1                   # the hook sets these; a direct run does not
cd p10 && promptfoo eval --no-cache -o results.json; python3 analyze.py       # keyless
cd p11 && promptfoo eval --no-cache -o results.json; python3 summarize.py     # keyless
```

A direct `promptfoo eval` asks for approval, because in any other folder it calls a paid model. Only p1, p10 and
p11 are keyless. Before running one of them yourself, check that `ANTHROPIC_API_KEY` is not set
(`test -z "$ANTHROPIC_API_KEY"`).

## 4. Try to break it

The checks are the product here, so a check that cannot fail is the bug to look for. Break one thing, run step 2,
confirm the named step fails, then undo it with `git checkout`.

| Break | Step that must fail |
|---|---|
| the retriever in `p1/retrieve.py` | p1 results match the README |
| one check in `p10/checks.py`, for example invert `v1_leak` | p10 results match the README |
| one `success` value in a `pN/evidence*.json` | saved outputs match the README |
| an exit code in `p4/gate.py` | release gate self-test |

If you changed a check, a retriever or a summary script, add the break that matches your change and show that it is
caught. If nothing catches it, say so: that is a finding, not something to hide.

## 5. Never as part of verifying

- No run that calls a model: p2 to p9, the p11 RAG config, p12 and p13 use the Anthropic API and cost money.
- No `promptfoo redteam generate --remote` and no `promptfoo share`: both send data to promptfoo's service.
- Do not edit an expected value in `ci/check_*.py`, a label file or an evidence file to make a step pass.

## 6. Report

List each command you ran, its exit code and the line that proves the result. Say which experiments you could not
re-run because they need a model, and that their numbers were only recomputed from the saved outputs.
