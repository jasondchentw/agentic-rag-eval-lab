"""P11：只用「開發題」做三個決定，寫進 threshold.json：
  1. 每個向量模型的相似度門檻
  2. 混合搜尋要用哪一種中文斷詞、哪一個向量模型（各選開發題分數最高的）
  3. 混合搜尋的門檻
held-out 題在這裡只會被算成向量（存進快取），不會看它的答案。
用法：../.venv/bin/python tune_threshold.py
"""
import json, os
import numpy as np
import retrievers as R

HERE = os.path.dirname(os.path.abspath(__file__))
questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
dev = [q for q in questions if q["set"] == "dev"]
grid = [round(float(t), 2) for t in np.arange(0.10, 0.91, 0.05)]

def pick(acc):
    """最高分那一段門檻的中間值，比取邊界穩"""
    best = max(acc.values())
    ts = [t for t in grid if acc[t] == best]
    return ts[len(ts) // 2], best, ts

# 先把所有文字的向量算好存進快取（之後跑 promptfoo 就不用再問 Ollama）
for model in R.MODELS:
    R.embed([R.CORPUS[i] for i in R.IDS] + [q["query"] for q in questions], model)
print(f"文件 {len(R.IDS)} 份，問題 {len(questions)} 題（開發題 {len(dev)} 題），向量來源：{R.EMBEDDER}\n")

# --- BM25：三種斷詞在開發題的分數（沒有門檻要調） ---
bm25_dev = {}
for tok in R.TOKENIZERS:
    bm25_dev[tok] = sum(R.retrieve(q["query"], "bm25", tokenizer=tok)[0] == q["gold"] for q in dev)
    print(f"BM25 斷詞 {tok:8} 開發題 {bm25_dev[tok]}/{len(dev)}")
zh = ["bigram", "jieba"]                                     # 平手時選 bigram（不需要額外安裝）
hybrid_tok = max(zh, key=lambda t: (bm25_dev[t], t == "bigram"))
print(f"→ 混合搜尋用的斷詞：{hybrid_tok}\n")

# --- 語意搜尋：每個模型各自的門檻 ---
semantic = {}
for model in R.MODELS:
    print(f"模型 {model}：開發題最接近的文件和相似度")
    for q in dev:
        doc, sim = R.semantic_ranked(q["query"], model)[0]
        mark = "✓" if doc == q["gold"] else ("—" if q["gold"] == "NONE" else "✗")
        print(f"  {mark} {sim:.2f}  最接近 {doc:10} 正確 {q['gold']:10} [{q['kind']}] {q['query']}")
    acc = {t: sum(R.retrieve(q["query"], "semantic", model=model, threshold=t)[0] == q["gold"] for q in dev) for t in grid}
    t, best, ts = pick(acc)
    semantic[model] = {"threshold": t, "dev_correct": best}
    print("  門檻 → 答對題數：" + "  ".join(f"{g:.2f}:{acc[g]}" for g in grid))
    print(f"  最高 {best}/{len(dev)}，出現在 {ts[0]:.2f}–{ts[-1]:.2f}，選 {t:.2f}\n")
print("  （— 表示這題沒有正確文件，理想情況是相似度低於門檻）\n")

# 平手時選 bge-m3（它本來就是為多語言設計的）
hybrid_model = max(R.MODELS, key=lambda m: (semantic[m]["dev_correct"], m == "bge-m3"))
acc = {t: sum(R.retrieve(q["query"], "hybrid", tokenizer=hybrid_tok, model=hybrid_model, threshold=t)[0] == q["gold"] for q in dev) for t in grid}
t, best, ts = pick(acc)
print(f"混合搜尋（{hybrid_tok} + {hybrid_model}）門檻 → 答對題數：" + "  ".join(f"{g:.2f}:{acc[g]}" for g in grid))
print(f"  最高 {best}/{len(dev)}，出現在 {ts[0]:.2f}–{ts[-1]:.2f}，選 {t:.2f}\n")

json.dump({"embedder": R.EMBEDDER, "tuned_on": "dev", "dev_total": len(dev),
           "bm25_dev_correct": bm25_dev, "semantic": semantic,
           "hybrid": {"tokenizer": hybrid_tok, "model": hybrid_model, "threshold": t, "dev_correct": best}},
          open(os.path.join(HERE, "threshold.json"), "w", encoding="utf-8"), indent=1)
print("已寫入 threshold.json")
