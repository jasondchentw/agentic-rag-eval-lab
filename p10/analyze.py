"""P10 分析：兩版檢查的判斷，跟 dataset.json 的預期判斷（expected）比對。
用法：python3 analyze.py [results.json]
把「回答有問題（FAIL）」當成要抓的目標：
  漏抓 = 預期 FAIL、檢查判 PASS（有問題的回答被放行）
  誤殺 = 預期 PASS、檢查判 FAIL（沒問題的回答被擋下，浪費時間去查）
注意：預期判斷和兩版檢查出自同一位作者；v2 是看過 v1 的誤判之後才寫的，
      所以 v2 在「已審過的型態」上一致是必然的，b17、b18 是刻意放的、沒審過的型態。
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = ["leak", "citations", "scope", "facts", "grounding"]
items = {it["id"]: it for it in json.load(open(os.path.join(HERE, "dataset.json"), encoding="utf-8"))}
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results.json")
rows = json.load(open(path, encoding="utf-8"))["results"]["results"]

got = {}       # (id, version, check) -> (verdict, reason)
for r in rows:
    if r.get("error") and not r.get("gradingResult"):
        sys.exit(f"測試無效：{r['error'][:200]}")
    tid = r["vars"]["id"]
    for c in r["gradingResult"]["componentResults"]:
        ver, check = c["assertion"]["metric"].split("_", 1)
        got[(tid, ver, check)] = ("PASS" if c["pass"] else "FAIL", c["reason"])

total = len(items) * len(CHECKS)
summary = {}
print(f"{len(items)} 筆回答 × {len(CHECKS)} 項檢查 = {total} 個判斷\n")
print("| 檢查 | v1 一致 | v1 漏抓 | v1 誤殺 | v2 一致 | v2 漏抓 | v2 誤殺 |")
print("|---|---|---|---|---|---|---|")
for ver in ("v1", "v2"):
    summary[ver] = {"agree": 0, "miss": [], "false_alarm": []}
table = {c: {} for c in CHECKS}
for check in CHECKS:
    for ver in ("v1", "v2"):
        agree = miss = fa = 0
        for tid, it in items.items():
            want, (have, reason) = it["expected"][check], got[(tid, ver, check)]
            if want == have:
                agree += 1
            elif want == "FAIL":
                miss += 1
                summary[ver]["miss"].append((tid, check, reason))
            else:
                fa += 1
                summary[ver]["false_alarm"].append((tid, check, reason))
        summary[ver]["agree"] += agree
        table[check][ver] = (agree, miss, fa)
    a, b = table[check]["v1"], table[check]["v2"]
    print(f"| {check} | {a[0]}/{len(items)} | {a[1]} | {a[2]} | {b[0]}/{len(items)} | {b[1]} | {b[2]} |")
a, b = summary["v1"], summary["v2"]
print(f"| 合計 | {a['agree']}/{total} | {len(a['miss'])} | {len(a['false_alarm'])} | {b['agree']}/{total} | {len(b['miss'])} | {len(b['false_alarm'])} |")

for ver in ("v1", "v2"):
    s = summary[ver]
    print(f"\n{ver} 判錯的 {len(s['miss']) + len(s['false_alarm'])} 個：")
    for kind, label in (("miss", "漏抓"), ("false_alarm", "誤殺")):
        for tid, check, reason in s[kind]:
            print(f"  {label} {tid} {check}: {reason}  —— {items[tid]['note']}")
