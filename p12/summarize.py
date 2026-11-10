"""P12：整理 results.json。用法：../.venv/bin/python summarize.py"""
import json, os
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))["results"]["results"]

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if len(errors) > 0.05 * len(rows):
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)
if errors:
    print(f"⚠️ 有 {len(errors)} 筆 ERROR 被排除，下面的分母會因此變小：")
    for q in sorted({r["vars"]["query"] for r in errors}):
        print(f"   {q}")
    print()
rows = [r for r in rows if r not in errors]

runs, info, tokens = defaultdict(list), {}, defaultdict(list)
for r in rows:
    label, q = r["provider"].get("label"), r["vars"]["query"]
    resp = r.get("response") or {}
    reason = ((r.get("gradingResult") or {}).get("componentResults") or [{}])[0].get("reason", "")
    runs[(label, q)].append((bool(r["success"]), str(resp.get("output")), resp.get("metadata") or {}, reason))
    info[q] = r["testCase"]["metadata"]
    tokens[label].append((resp.get("tokenUsage") or {}).get("prompt", 0))
labels = [l for l in ("一份文件", "三份文件") if any(k[0] == l for k in runs)]
n = max(len(v) for v in runs.values())
print(f"每題重跑 {n} 次；一題要 {n} 次都正確才算「穩定正確」\n")

def count(label, pred):
    qs = [q for (l, q) in runs if l == label and pred(info[q])]
    return f"{sum(all(v[0] for v in runs[(label, q)]) for q in qs)}/{len(qs)}"

print("做法        有答案   無答案   保留題   正確文件有交給模型   平均輸入 token")
for l in labels:
    ans = [q for (ll, q) in runs if ll == l and info[q]["gold"] != "NONE"]
    got = sum(info[q]["gold"] in runs[(l, q)][0][2].get("retrieved", []) for q in ans)
    print(f"{l}  {count(l, lambda m: m['gold'] != 'NONE'):>8}{count(l, lambda m: m['gold'] == 'NONE'):>9}"
          f"{count(l, lambda m: m['set'] == 'heldout'):>9}   {f'{got}/{len(ans)}':>12}"
          f"   {sum(tokens[l]) / len(tokens[l]):>12.0f}")

print("\n每一次執行的結果分類（次數）")
for l in labels:
    c = Counter(v[3].split("：")[0] for (ll, _), vs in runs.items() if ll == l for v in vs)
    print(f"  {l}：" + "，".join(f"{k} {c[k]}" for k in sorted(c, key=lambda k: -c[k])))

# 對照 P11c 的人工標註：只看人判定「文件直接寫了答案」的題目
path = os.path.join(HERE, "..", "p11", "answer_labels.json")
if os.path.exists(path):
    human = {k: v["label"] for k, v in json.load(open(path, encoding="utf-8"))["labels"].items()}
    direct = lambda m: m["gold"] != "NONE" and human.get(m["id"]) == 1
    print("\n只看 P11c 人工判定「文件直接寫了答案」的題目（標註的是排名第一的那份文件）")
    for l in labels:
        print(f"  {l}：{count(l, direct)}")

for l in labels:
    bad = [(q, v) for (ll, q), v in runs.items() if ll == l and not all(x[0] for x in v)]
    print(f"\n{l}：沒有穩定正確的 {len(bad)} 題")
    for q, v in sorted(bad, key=lambda x: (info[x[0]]["set"], info[x[0]]["kind"])):
        md = info[q]; k = sum(x[0] for x in v)
        print(f"  [{md['set']}][{md['kind']}] {q}（正確 {md['gold']}；交給模型：{'、'.join(v[0][2].get('retrieved', []))}）")
        print(f"      正確 {k}/{len(v)} 次" + ("  ⚠️ 不穩定" if k else ""))
        for reason, out in dict.fromkeys((x[3], x[1]) for x in v if not x[0]):
            print(f"      {reason}\n        輸出：{out[:150]}")

print("\n判定為正確回答的題目，各印第一次的輸出（請人工看一眼內容和出處對不對）")
for l in labels:
    print(f"  ── {l}")
    for (ll, q), v in runs.items():
        if ll == l and info[q]["gold"] != "NONE" and all(x[0] for x in v):
            print(f"  {q}\n      → {v[0][1][:150]}")
