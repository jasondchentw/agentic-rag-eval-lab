"""P11c：人工標註「只看系統找到的這份文件，能不能回答客人的問題？」

為什麼要標：P11b 的預期答案沿用檢索的標註（哪一份文件相關），但「文件相關」不等於「文件有寫答案」。
這支程式把 24 題各配上 bge-m3 實際找到的那份文件，順序打亂，一題一題問。畫面上不會出現模型的回答。

用法：../.venv/bin/python label_answerable.py
結果存在 answer_labels.json，每一題花的秒數也會記下來。
"""
import json, os, random, time
from datetime import date

import retrievers as R

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "answer_labels.json")
CHOICES = {"1": "能，文件直接寫了答案", "2": "只能回答一部分，或要自己推論", "3": "不能，文件沒有回答這個問題"}

questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
items = [(q, R.semantic_ranked(q["query"], "bge-m3")[0][0]) for q in questions]
random.shuffle(items)

print("一共 24 題。每一題請只根據畫面上那份文件判斷，不要用你自己知道的事補上。")
print("輸入 1、2 或 3 後按 Enter。輸入 u 可以回到上一題重答。\n")
labels, i, started = {}, 0, time.time()
while i < len(items):
    q, doc = items[i]
    print(f"───── 第 {i + 1}/{len(items)} 題 ─────")
    print(f"客人問：{q['query']}")
    print(f"系統找到的文件：{R.CORPUS[doc]}\n")
    print("只看這份文件，能不能回答客人的問題？")
    for k, v in CHOICES.items():
        print(f"  {k} = {v}")
    t0 = time.time()
    ans = input("你的判斷：").strip().lower()
    if ans == "u" and i > 0:
        i -= 1
        print("（回到上一題）\n")
        continue
    if ans not in CHOICES:
        print("請輸入 1、2 或 3。\n")
        continue
    labels[q["id"]] = {"doc": doc, "label": int(ans), "seconds": round(time.time() - t0, 1)}
    print()
    i += 1

total = round(time.time() - started)
json.dump({"labeller": "human (repo owner)", "date": date.today().isoformat(), "seconds_total": total,
           "blind": False,
           "note": "標註時看不到模型的回答，但標註者事前已經知道模型在哪幾題拒答，所以不是盲測。",
           "choices": CHOICES, "labels": dict(sorted(labels.items()))},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
counts = {k: sum(v["label"] == int(k) for v in labels.values()) for k in CHOICES}
print(f"完成，共花 {total} 秒。1：{counts['1']} 題，2：{counts['2']} 題，3：{counts['3']} 題。已存到 answer_labels.json")
