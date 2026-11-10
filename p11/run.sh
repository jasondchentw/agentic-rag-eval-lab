#!/bin/bash
# P11 一次跑完：裝 jieba、下載向量模型、用開發題調門檻、跑 promptfoo、印出結果表
# 用法：bash p11/run.sh
set -e
cd "$(dirname "$0")"
ROOT="$(cd .. && pwd)"
PY="$ROOT/.venv/bin/python"

"$PY" -c "import jieba" 2>/dev/null || "$ROOT/.venv/bin/pip" install -q jieba
ollama list >/dev/null 2>&1 || { echo "連不上 Ollama，請先打開 Ollama 再重跑"; exit 1; }
for m in all-minilm bge-m3; do
  ollama list | grep -q "^$m" || ollama pull "$m"
done

"$PY" tune_threshold.py 2>&1 | tee tune.log
PROMPTFOO_PYTHON="$PY" promptfoo eval --no-cache --no-table -o results.json || true
"$PY" summarize.py 2>&1 | tee summary.log
