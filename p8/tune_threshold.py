"""P8：只用「開發題」決定相似度門檻，寫進 threshold.json。
held-out 題在這裡只會被算成向量（存進快取），不會看它的答案。
用法：python3 tune_threshold.py
"""
import json, os
import numpy as np
import retrievers as R

HERE = os.path.dirname(os.path.abspath(__file__))
questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
dev = [q for q in questions if q["set"] == "dev"]

# 先把所有文字的向量算好存進快取（之後跑 promptfoo 就不用再問 Ollama）
R.embed([R.CORPUS[i] for i in R.IDS] + [q["query"] for q in questions])
print(f"向量模型：{R.MODEL}，文件 {len(R.IDS)} 份，問題 {len(questions)} 題（開發題 {len(dev)} 題）\n")

print("開發題：最接近的文件和相似度")
for q in dev:
    doc, sim = R.semantic_ranked(q["query"])[0]
    mark = "✓" if doc == q["gold"] else ("—" if q["gold"] == "NONE" else "✗")
    print(f"  {mark} {sim:.2f}  最接近 {doc:10} 正確 {q['gold']:10} [{q['kind']}] {q['query']}")
print("  （— 表示這題沒有正確文件，理想情況是相似度低於門檻）\n")

grid = [round(float(t), 2) for t in np.arange(0.10, 0.91, 0.05)]
chosen, table = {}, {}
for mode in ("semantic", "hybrid"):
    acc = {t: sum(R.retrieve(q["query"], mode, t)[0] == q["gold"] for q in dev) for t in grid}
    best = max(acc.values())
    best_ts = [t for t in grid if acc[t] == best]
    chosen[mode] = best_ts[len(best_ts) // 2]             # 最佳範圍的中間值，比取邊界穩
    table[mode] = acc
    print(f"{mode}：門檻 → 開發題答對題數（共 {len(dev)} 題）")
    print("  " + "  ".join(f"{t:.2f}:{acc[t]}" for t in grid))
    print(f"  最高 {best}/{len(dev)}，出現在 {best_ts[0]:.2f}–{best_ts[-1]:.2f}，選 {chosen[mode]:.2f}\n")

json.dump({"model": R.MODEL, "semantic": chosen["semantic"], "hybrid": chosen["hybrid"],
           "tuned_on": "dev", "dev_correct": {m: table[m][chosen[m]] for m in chosen}, "dev_total": len(dev)},
          open(os.path.join(HERE, "threshold.json"), "w", encoding="utf-8"), indent=1)
print("已寫入 threshold.json")
