"""P8b：整理 results.rag.json。用法：python3 summarize_rag.py"""
import json, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.rag.json"), encoding="utf-8"))["results"]["results"]

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if len(errors) > 0.05 * len(rows):
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)
rows = [r for r in rows if r not in errors]

# runs[(label, query)] = [(pass, output, meta), ...]  同一題重跑多次
runs, info = defaultdict(list), {}
for r in rows:
    md = r["testCase"]["metadata"]; key = (r["provider"].get("label"), r["vars"]["query"])
    meta = (r.get("response") or {}).get("metadata") or {}
    runs[key].append((bool(r["success"]), str((r.get("response") or {}).get("output")), meta))
    info[r["vars"]["query"]] = md
labels = list(dict.fromkeys(k[0] for k in runs))
n = max(len(v) for v in runs.values())
print(f"每題重跑 {n} 次；一題要 {n} 次都正確才算「穩定正確」" + (f"（另有 {len(errors)} 筆 ERROR 已排除）" if errors else "") + "\n")

def count(label, pred):
    qs = [q for (l, q) in runs if l == label and pred(info[q])]
    ok = sum(all(p for p, _, _ in runs[(label, q)]) for q in qs)
    return f"{ok}/{len(qs)}"

print(f"{'做法':10}{'dev':>7}{'held-out':>10}   held-out：有答案  無答案   全部 24 題：有答案  無答案")
for l in labels:
    print(f"{l:10}{count(l, lambda m: m['set'] == 'dev'):>7}{count(l, lambda m: m['set'] == 'heldout'):>10}"
          f"   {count(l, lambda m: m['set'] == 'heldout' and m['gold'] != 'NONE'):>14}"
          f"{count(l, lambda m: m['set'] == 'heldout' and m['gold'] == 'NONE'):>8}"
          f"   {count(l, lambda m: m['gold'] != 'NONE'):>16}{count(l, lambda m: m['gold'] == 'NONE'):>8}")

calls = {l: sum(m.get("llm_called", False) for (ll, _), v in runs.items() if ll == l for _, _, m in v) for l in labels}
print("\n模型呼叫次數：" + "，".join(f"{l} {c}" for l, c in calls.items()))

for l in labels:
    bad = [(q, v) for (ll, q), v in runs.items() if ll == l and not all(p for p, _, _ in v)]
    print(f"\n{l}：沒有穩定正確的 {len(bad)} 題")
    for q, v in sorted(bad, key=lambda x: (info[x[0]]["set"], info[x[0]]["kind"])):
        md = info[q]; k = sum(p for p, _, _ in v); meta = v[0][2]
        flag = "" if k == 0 else "  ⚠️ 不穩定"
        print(f"  [{md['set']}][{md['kind']}] {q}")
        print(f"      正確 {k}/{len(v)} 次{flag}｜應該{'放棄' if md['gold'] == 'NONE' else '回答'}｜最接近 {meta.get('nearest')}，相似度 {meta.get('sim')}")
        wrong = next(o for p, o, _ in v if not p)
        print(f"      答錯時的輸出：{wrong[:170]}")
