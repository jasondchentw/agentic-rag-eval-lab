"""P11：把 results.json 整理成「版本 × 題組 × 題型」的表。用法：../.venv/bin/python summarize.py"""
import json, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))
rows = data["results"]["results"]
thr_path = os.path.join(HERE, "threshold.json")
thr = json.load(open(thr_path, encoding="utf-8")) if os.path.exists(thr_path) else {}

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if errors:
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)

stats = defaultdict(lambda: [0, 0]); fails = defaultdict(list); none = defaultdict(int)
for r in rows:
    label = r["provider"].get("label"); md = r["testCase"].get("metadata") or {}
    none[label] += (r.get("response") or {}).get("output") == "NONE"
    for key in ((label, md["set"], "all"), (label, md["set"], md["kind"])):
        stats[key][0] += bool(r["success"]); stats[key][1] += 1
    if not r["success"]:
        meta = (r.get("response") or {}).get("metadata") or r.get("metadata") or {}
        fails[label].append((md["set"], md["kind"], r["vars"]["query"], md["gold"], (r.get("response") or {}).get("output"), meta.get("sim")))

def width(s):                                               # 中文字佔兩格，對齊用
    return sum(2 if ord(c) > 0x2e7f else 1 for c in s)
def pad(s, n):
    return s + " " * max(0, n - width(s))

seen = list(dict.fromkeys(r["provider"].get("label") for r in rows))
order = [p.get("label") for p in (data.get("config") or {}).get("providers", []) if isinstance(p, dict)]
labels = [l for l in order if l in seen] + [l for l in seen if l not in order]
kinds = ["exact", "synonym", "colloquial", "negative"]
if thr:
    print("由開發題決定的設定：")
    for m, v in thr["semantic"].items():
        print(f"  語意搜尋 {m} 門檻 {v['threshold']}")
    h = thr["hybrid"]
    print(f"  混合搜尋 = {h['tokenizer']} + {h['model']}，門檻 {h['threshold']}\n")
n_q = len(rows) // len(labels)
print(pad("版本", 18) + f"{'dev':>7}{'held-out':>10}  " + pad("答NONE", 9) + "held-out 各題型：" + "  ".join(kinds))
for l in labels:
    f = lambda s, k="all": "{}/{}".format(*stats[(l, s, k)])
    print(pad(l, 18) + f"{f('dev'):>7}{f('heldout'):>10}  " + pad(f"{none[l]}/{n_q}", 9) + " " * 17
          + "  ".join(f"{f('heldout', k):>{len(k)}}" for k in kinds))
print("\n答NONE = 24 題裡回答「找不到」的次數（正確答案是 6 次）。這個數字離 6 很遠，表示分數不能只看總分。")
for l in labels:
    print(f"\n{l} 的失敗（{len(fails[l])} 題）")
    for s, k, q, gold, out, sim in sorted(fails[l]):
        print(f"  [{s}][{k}] {q}\n      正確 {gold}，實際 {out}" + (f"，相似度 {sim}" if sim is not None else ""))
