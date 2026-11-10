#!/bin/bash
# P13 一次跑完：24 題 × 3 個版本 × 10 次 = 720 次模型呼叫（防護版重問時會再多幾次）。
# 需要 ANTHROPIC_API_KEY，不需要 Ollama。大約五分鐘。
# 用法：bash p13/run.sh
set -e
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
PY="$ROOT/.venv/bin/python"

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo "找不到 ANTHROPIC_API_KEY。請先在這個終端機視窗設定好再重跑。"
  exit 1
fi

PROMPTFOO_PYTHON="$PY" promptfoo eval --repeat 10 --no-cache --no-table -o results.json || true
"$PY" summarize.py 2>&1 | tee summary_output.txt
