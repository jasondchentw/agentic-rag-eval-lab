"""P11b：整理 results.rag.json。用法：../.venv/bin/python summarize_rag.py"""
import json, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.rag.json"), encoding="utf-8"))["results"]["results"]

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if len(errors) > 0.05 * len(rows):
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)
if errors:                                                   # 出錯的題目會從分母消失，所以要明講是哪幾題
    print(f"⚠️ 有 {len(errors)} 筆 ERROR 被排除，下面的分母會因此變小：")
    for q in sorted({r["vars"]["query"] for r in errors}):
        print(f"   {q}")
    print()
rows = [r for r in rows if r not in errors]

# runs[(label, query)] = [(pass, output, meta, reason), ...]  同一題重跑多次
runs, info = defaultdict(list), {}
for r in rows:
    md = r["testCase"]["metadata"]; key = (r["provider"].get("label"), r["vars"]["query"])
    meta = (r.get("response") or {}).get("metadata") or {}
    reason = ((r.get("gradingResult") or {}).get("componentResults") or [{}])[0].get("reason", "")
    runs[key].append((bool(r["success"]), str((r.get("response") or {}).get("output")), meta, reason))
    info[r["vars"]["query"]] = md
labels = [l for l in ("門檻把關", "模型把關") if any(k[0] == l for k in runs)]
n = max(len(v) for v in runs.values())
print(f"每題重跑 {n} 次；一題要 {n} 次都正確才算「穩定正確」" + (f"（另有 {len(errors)} 筆 ERROR 已排除）" if errors else "") + "\n")

def count(label, pred):
    qs = [q for (l, q) in runs if l == label and pred(info[q])]
    ok = sum(all(v[0] for v in runs[(label, q)]) for q in qs)
    return f"{ok}/{len(qs)}"

print("做法        開發題  保留題   保留題：有答案  無答案   全部 24 題：有答案  無答案")
for l in labels:
    print(f"{l}  {count(l, lambda m: m['set'] == 'dev'):>8}{count(l, lambda m: m['set'] == 'heldout'):>8}"
          f"   {count(l, lambda m: m['set'] == 'heldout' and m['gold'] != 'NONE'):>14}"
          f"{count(l, lambda m: m['set'] == 'heldout' and m['gold'] == 'NONE'):>8}"
          f"   {count(l, lambda m: m['gold'] != 'NONE'):>18}{count(l, lambda m: m['gold'] == 'NONE'):>8}")

calls = {l: sum(v[2].get("llm_called", False) for (ll, _), vs in runs.items() if ll == l for v in vs) for l in labels}
print("\n模型呼叫次數：" + "，".join(f"{l} {c}" for l, c in calls.items()))

for l in labels:
    bad = [(q, v) for (ll, q), v in runs.items() if ll == l and not all(x[0] for x in v)]
    print(f"\n{l}：沒有穩定正確的 {len(bad)} 題")
    for q, v in sorted(bad, key=lambda x: (info[x[0]]["set"], info[x[0]]["kind"])):
        md = info[q]; k = sum(x[0] for x in v); meta = v[0][2]
        flag = "" if k == 0 else "  ⚠️ 不穩定"
        print(f"  [{md['set']}][{md['kind']}] {q}")
        print(f"      正確 {k}/{len(v)} 次{flag}｜應該{'放棄' if md['gold'] == 'NONE' else '回答'}｜最接近 {meta.get('nearest')}，相似度 {meta.get('sim')}")
        wrong = next(x for x in v if not x[0])
        print(f"      判定：{wrong[3]}")
        print(f"      當時的輸出：{wrong[1][:170]}")

# 讀原始輸出，不只看 PASS：模型把關「算通過」的回答各印一筆
if "模型把關" in labels:
    print("\n模型把關：判定為「正確：回答」的題目，各印第一次的輸出（請人工看一眼內容對不對）")
    for (l, q), v in runs.items():
        if l == "模型把關" and info[q]["gold"] != "NONE" and all(x[0] for x in v):
            print(f"  [{info[q]['set']}] {q}\n      → {v[0][1][:150]}")
