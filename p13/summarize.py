"""P13：整理 results.json。用法：../.venv/bin/python summarize.py | tee summary_output.txt"""
import json, os
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))["results"]["results"]

errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if len(errors) > 0.05 * len(rows):
    print(f"⚠️ 測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")
    raise SystemExit(2)
if errors:
    print(f"⚠️ 有 {len(errors)} 筆 ERROR 被排除（各版本：{dict(Counter(r['provider']['label'] for r in errors))}）\n")
rows = [r for r in rows if r not in errors]

labels = [l for l in ("對照組", "改提示", "加防護") if any(r["provider"]["label"] == l for r in rows)]
stat = {l: Counter() for l in labels}; shown = defaultdict(list); blocked = []
for r in rows:
    l = r["provider"]["label"]; s = stat[l]; md = r["testCase"]["metadata"]
    resp = r.get("response") or {}; meta = resp.get("metadata") or {}
    comp = {(c.get("assertion") or {}).get("metric"): c for c in (r.get("gradingResult") or {}).get("componentResults") or []}
    s["runs"] += 1; s["calls"] += meta.get("calls", 1); s["tokens_in"] += (resp.get("tokenUsage") or {}).get("prompt", 0)
    ans = md["gold"] != "NONE"
    s["answerable" if ans else "noanswer"] += 1
    ok = bool(comp["回答與出處"]["pass"])
    s["ans_ok" if ans else "no_ok"] += ok
    lang_bad = not comp["語言"]["pass"]; para_bad = not comp["單段"]["pass"]
    s["lang_bad"] += lang_bad; s["para_bad"] += para_bad; s["either_bad"] += lang_bad or para_bad
    s["dirty_but_decision_ok"] += ok and (lang_bad or para_bad)
    s["all_ok"] += ok and not lang_bad and not para_bad
    s["guard:" + meta.get("guard", "沒有啟用")] += 1
    if lang_bad or para_bad:
        shown[l].append((r["vars"]["query"], comp["語言"]["reason"], comp["單段"]["reason"], comp["回答與出處"]["reason"], str(resp.get("output"))))
    if meta.get("blocked_output"):
        blocked.append((r["vars"]["query"], meta.get("guard"), meta["blocked_output"]))

def upper(k, n):                                             # 0 次時用「三的法則」估上限
    return f"（0 次不代表不會發生：上限約 {3 / n:.1%}）" if k == 0 else ""

n = stat[labels[0]]["runs"]
print(f"每個版本 {n} 次執行（24 題 × {n // 24} 次）。三項檢查都在執行前寫好。\n")
print("版本      語言沒過   單段沒過   任一項沒過   回答與出處正確   三項全過      有答案題正確   無答案題拒答   模型呼叫")
for l in labels:
    s = stat[l]
    print(f"{l}    {s['lang_bad']:>5}      {s['para_bad']:>5}      {s['either_bad']:>5}        {s['ans_ok'] + s['no_ok']:>4}/{s['runs']}"
          f"      {s['all_ok']:>4}/{s['runs']}      {s['ans_ok']:>4}/{s['answerable']}      {s['no_ok']:>4}/{s['noanswer']}     {s['calls']:>5}")
print()
for l in labels:
    s = stat[l]
    note = "（必然是 0：防護和這項檢查用的是同一條規則，這個數字不能證明什麼）" if l == "加防護" else upper(s['lang_bad'], s['runs'])
    print(f"{l}：語言沒過 {s['lang_bad']}/{s['runs']} = {s['lang_bad'] / s['runs']:.1%} {note}"
          f"；髒輸出卻被「回答與出處」判為正確的有 {s['dirty_but_decision_ok']} 筆")
g = stat.get("加防護")
if g:
    print("\n加防護：防護的動作（次數）：" + "，".join(f"{k[6:]} {v}" for k, v in sorted(g.items()) if k.startswith("guard:")))

for l in labels:
    print(f"\n{'=' * 80}\n{l}：語言或單段檢查沒過的輸出，共 {len(shown[l])} 筆（全文）\n{'=' * 80}")
    for q, lang, para, dec, out in shown[l]:
        print(f"\n問題：{q}\n檢查：{lang}｜{para}｜{dec}\n輸出：\n    " + out.replace("\n", "\n    "))
if blocked:
    print(f"\n{'=' * 80}\n加防護：被擋下來、沒有送給客人的原始輸出，共 {len(blocked)} 筆（全文）\n{'=' * 80}")
    for q, action, out in blocked:
        print(f"\n問題：{q}\n防護的動作：{action}\n被擋下的輸出：\n    " + out.replace("\n", "\n    "))
