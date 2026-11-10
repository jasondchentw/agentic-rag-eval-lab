"""P8：把 results.json 整理成「版本 × 題組 × 題型」的表。用法：python3 summarize.py"""
import json, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))["results"]["results"]
thr = json.load(open(os.path.join(HERE, "threshold.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "threshold.json")) else {}

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if errors:
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)

stats = defaultdict(lambda: [0, 0]); fails = defaultdict(list)
for r in rows:
    label = r["provider"].get("label"); md = r["testCase"].get("metadata") or {}
    for key in ((label, md["set"], "all"), (label, md["set"], md["kind"])):
        stats[key][0] += bool(r["success"]); stats[key][1] += 1
    if not r["success"]:
        meta = (r.get("response") or {}).get("metadata") or r.get("metadata") or {}
        fails[label].append((md["set"], md["kind"], r["vars"]["query"], md["gold"], (r.get("response") or {}).get("output"), meta.get("sim")))

labels = list(dict.fromkeys(r["provider"].get("label") for r in rows))
kinds = ["exact", "synonym", "colloquial", "negative"]
print(f"門檻（由開發題決定）：{ {k: thr[k] for k in ('semantic', 'hybrid') if k in thr} }，向量模型：{thr.get('model')}\n")
print(f"{'版本':14}{'dev':>8}{'held-out':>10}   held-out 各題型：" + "  ".join(kinds))
for l in labels:
    f = lambda s, k="all": "{}/{}".format(*stats[(l, s, k)])
    print(f"{l:14}{f('dev'):>8}{f('heldout'):>10}   " + "  ".join(f"{f('heldout', k):>{len(k)}}" for k in kinds))
for l in labels:
    print(f"\n{l} 的失敗（{len(fails[l])} 題）")
    for s, k, q, gold, out, sim in sorted(fails[l]):
        print(f"  [{s}][{k}] {q}\n      正確 {gold}，實際 {out}" + (f"，相似度 {sim}" if sim is not None else ""))
