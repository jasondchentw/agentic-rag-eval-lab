#!/usr/bin/env python3
"""Claude Code Stop hook, and a local runner for the keyless checks.

As a Stop hook (no arguments): Claude may not finish while the checks fail.
  exit 0 = Claude may stop; exit 2 = Claude is sent back, stderr is the reason.
  Skipped when the repo equals origin/main (CI checked it) or equals the last state that passed here.
  After MAX_BLOCKS failures in one turn it lets Claude stop and warns the user, so it cannot loop forever.
By hand:  python3 .claude/hooks/check_before_stop.py --all     run every step and print each result.

The steps are the ones in .github/workflows/ci.yml. None calls a model: credential env vars are removed first.
promptfoo writes its results and its own database to a temp folder, so nothing in the repo or in ~/.promptfoo changes.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MAX_BLOCKS = 3
TOTAL_SECONDS = 240  # below the 300 s hook timeout: a hook that times out would let Claude stop unchecked
PROMPTFOO_VERSION = "0.125.1"  # the version CI installs; the README numbers were produced with it
ROOT = Path(__file__).resolve().parents[2]
CREDENTIAL = re.compile(r"^(ANTHROPIC_|OPENAI_|GOOGLE_API_KEY|GEMINI_|PROMPTFOO_API_KEY|.*_API_KEY$|.*_SECRET$|.*_TOKEN$)")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def fingerprint():
    out = git("ls-files", "-z", "--cached", "--others", "--exclude-standard").stdout
    h = hashlib.sha256()
    for name in sorted(set(filter(None, out.split("\0")))):
        h.update(name.encode() + b"\0")
        p = ROOT / name
        if p.is_file():
            h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def same_as_main():
    untracked = git("ls-files", "--others", "--exclude-standard").stdout.strip()
    return not untracked and git("diff", "--quiet", "origin/main").returncode == 0


def steps(tmp):
    """(name, command, working folder, exit codes that are fine). promptfoo exits 100 when a test fails;
    p1, p10 and p11 have failing tests by design, so the step after each one compares the counts instead."""
    return [
        ("release gate self-test", ["bash", "ci/test_gate.sh"], ".", (0,)),
        ("p1 retrieval eval", ["promptfoo", "eval", "--no-cache", "--no-table", "-o", f"{tmp}/p1.json"], "p1", (0, 100)),
        ("p1 results match the README", ["python3", "ci/check_p1.py", f"{tmp}/p1.json"], ".", (0,)),
        ("p10 render model self-test", ["python3", "p10/test_render.py"], ".", (0,)),
        ("p10 check audit", ["promptfoo", "eval", "--no-cache", "--no-table", "-o", f"{tmp}/p10.json"], "p10", (0, 100)),
        ("p10 results match the README", ["python3", "ci/check_p10.py", f"{tmp}/p10.json"], ".", (0,)),
        ("p11 Chinese retrieval eval", ["promptfoo", "eval", "--no-cache", "--no-table", "-o", f"{tmp}/p11.json"], "p11", (0, 100)),
        ("p11 results match the README", ["python3", "ci/check_p11.py", f"{tmp}/p11.json"], ".", (0,)),
        ("check functions self-test", ["node", "--test", "ci/checks.test.js"], ".", (0,)),
        ("saved outputs match the README", ["python3", "ci/check_evidence.py"], ".", (0,)),
    ]


def first_failure(verbose):
    venv = ROOT / ".venv" / "bin"
    python = str(venv / "python") if (venv / "python").exists() else shutil.which("python3")
    if subprocess.run([python, "-c", "import rank_bm25, jieba"], capture_output=True).returncode:
        return "The Python dependencies are not installed. Run:\npython3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    if not shutil.which("promptfoo") or not shutil.which("node"):
        return f"promptfoo is not installed. Run: npm install -g promptfoo@{PROMPTFOO_VERSION}"
    env = {k: v for k, v in os.environ.items() if not CREDENTIAL.match(k)}
    with tempfile.TemporaryDirectory(prefix="rag-lab-check-") as tmp:
        env.update(PROMPTFOO_DISABLE_TELEMETRY="1", PROMPTFOO_DISABLE_UPDATE="1", PROMPTFOO_PYTHON=python,
                   PROMPTFOO_CONFIG_DIR=f"{tmp}/promptfoo", NO_COLOR="1",
                   PATH=(f"{venv}{os.pathsep}" if venv.exists() else "") + os.environ["PATH"])
        version = subprocess.run(["promptfoo", "--version"], capture_output=True, text=True, env=env).stdout.strip()
        if verbose and version != PROMPTFOO_VERSION:
            print(f"note: promptfoo {version} is installed; CI uses {PROMPTFOO_VERSION}")
        deadline = time.time() + TOTAL_SECONDS
        for name, cmd, cwd, fine in steps(tmp):
            started = time.time()
            try:
                r = subprocess.run(cmd, cwd=ROOT / cwd, env=env, capture_output=True, text=True, timeout=max(1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                return f"{name}: `{' '.join(cmd)}` did not finish in time."
            if verbose:
                print(f"{'ok  ' if r.returncode in fine else 'FAIL'} {name} (exit {r.returncode}, {time.time() - started:.0f}s)")
            if r.returncode not in fine:
                tail = "\n".join((r.stdout + "\n" + r.stderr).strip().splitlines()[-40:])
                return f"{name}: `{' '.join(cmd)}` (in {cwd}) failed with exit {r.returncode}. Last lines:\n{tail}"
    return None


def main():
    if "--all" in sys.argv:
        failure = first_failure(verbose=True)
        print(failure or "all keyless checks passed")
        return 1 if failure else 0
    try:
        hook_input = json.load(sys.stdin)
    except ValueError:
        hook_input = {}
    state_file = Path(git("rev-parse", "--absolute-git-dir").stdout.strip()) / "rag-lab-stop-check.json"
    try:
        state = json.loads(state_file.read_text())
    except (OSError, ValueError):
        state = {}
    now = fingerprint()
    if state.get("passed") == now or same_as_main():
        return 0
    failure = first_failure(verbose=False)
    if not failure:
        state_file.write_text(json.dumps({"passed": now}))
        return 0
    passed = {"passed": state["passed"]} if "passed" in state else {}
    blocks = (state.get("blocks", 0) if hook_input.get("stop_hook_active") else 0) + 1
    if blocks > MAX_BLOCKS:
        state_file.write_text(json.dumps(passed))
        first = failure.splitlines()[0]
        print(json.dumps({"systemMessage": f"Checks STILL FAIL after {MAX_BLOCKS} attempts; Claude was allowed to stop. Do not merge this. {first}"}))
        return 0
    state_file.write_text(json.dumps({**passed, "blocks": blocks}))
    print(f"{failure}\n\nNot done yet ({blocks}/{MAX_BLOCKS}). Fix the cause. A README number and its check must agree with a real run: "
          "do not edit an expected value, a label, an evidence file or this hook to get past it. If you cannot fix this, say so "
          "plainly and show the failing output.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
