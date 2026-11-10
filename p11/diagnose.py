"""P11 事後診斷：語意搜尋在保留題掉分，是「排名排錯」還是「門檻切錯」？

注意：這支程式會看保留題的答案，所以它印出來的數字只能用來解釋結果，
不能拿來重新選門檻。正式結果是 threshold.json 的設定跑出來的那一組。
只讀 embeddings_cache.json，不需要 Ollama。
用法：../.venv/bin/python diagnose.py
"""
import json, os
import numpy as np
import retrievers as R

HERE = os.path.dirname(os.path.abspath(__file__))
questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
settings = R.load_settings()
grid = [round(float(t), 2) for t in np.arange(0.45, 0.81, 0.05)]
sets = {"dev": "開發題", "heldout": "保留題"}

print("一、不看門檻，排名第一的文件是不是正確的那一份（只算有答案的題目）")
for model in R.MODELS:
    parts = []
    for s, name in sets.items():
        ans = [q for q in questions if q["set"] == s and q["gold"] != "NONE"]
        hit = sum(R.semantic_ranked(q["query"], model)[0][0] == q["gold"] for q in ans)
        parts.append(f"{name} {hit}/{len(ans)}")
    print(f"  {model:11} " + "，".join(parts))

model = settings["hybrid"]["model"]
chosen = settings["semantic"][model]["threshold"]
print(f"\n二、{model} 的相似度（保留題）。開發題選出的門檻是 {chosen}")
for q in (q for q in questions if q["set"] == "heldout"):
    doc, sim = R.semantic_ranked(q["query"], model)[0]
    kind = "沒有答案" if q["gold"] == "NONE" else ("排名正確" if doc == q["gold"] else "排名錯誤")
    cut = "低於門檻 → 回答找不到" if sim < chosen else "高於門檻 → 回傳文件"
    print(f"  {sim:.3f}  {kind}  {cut}  {q['query']}")

print(f"\n三、如果門檻換一個值，分數會是多少（事後觀察，不是正式結果）")
print("  門檻    " + "  ".join(f"{t:.2f}" for t in grid))
for s, name in sets.items():
    qs = [q for q in questions if q["set"] == s]
    row = [sum(R.retrieve(q["query"], "semantic", model=model, threshold=t)[0] == q["gold"] for q in qs) for t in grid]
    print(f"  {name}  " + "  ".join(f"{n:>4}" for n in row))
