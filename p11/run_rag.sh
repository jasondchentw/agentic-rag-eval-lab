#!/bin/bash
# P11b 一次跑完：每題跑 3 次，再印出結果表。需要 ANTHROPIC_API_KEY，不需要 Ollama
# 用法：bash p11/run_rag.sh
set -e
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
PY="$ROOT/.venv/bin/python"

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo "找不到 ANTHROPIC_API_KEY。請先在這個終端機視窗設定好（跟之前跑 P8b 的方式一樣）再重跑。"
  exit 1
fi

PROMPTFOO_PYTHON="$PY" promptfoo eval -c promptfooconfig.rag.yaml --repeat 3 --no-cache --no-table -o results.rag.json || true
"$PY" summarize_rag.py 2>&1 | tee summary_rag.log
