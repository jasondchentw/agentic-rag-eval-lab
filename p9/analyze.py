"""P9 分析：比較「參考答案」和 LLM 評審的判斷。
用法：python3 analyze.py                      參考答案 = 人工標註（human_labels.json）
      python3 analyze.py --reference design   參考答案 = 出題時的預期（design.json）
注意：出題預期不是人工標註。用 design 得到的數字只能說「評審是否照出題者的意思判斷」，
      不能當成評審已經過人工驗證。
把「答案有問題（FAIL）」當成要抓的目標：
  漏抓 = 人判 FAIL、評審判 PASS（最危險：有問題的答案被放行）
  誤殺 = 人判 PASS、評審判 FAIL（浪費時間：沒問題的答案被擋下）
"""
import json, os, sys, argparse
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("--reference", choices=["human", "design"], default="human")
ap.add_argument("--results", nargs="+", default=["results.json"],
                help="一個或多個 promptfoo 結果檔（同資料夾），例如 results.json results.fixed.json")
args = ap.parse_args()

HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda name: json.load(open(os.path.join(HERE, name), encoding="utf-8"))

items = {it["id"]: it for it in load("dataset.json")}
design = load("design.json")
rows = [r for name in args.results for r in load(name)["results"]["results"]]

if args.reference == "human":
    REF = "人工"
    human = {k: v["verdict"] for k, v in load("human_labels.json").items()}
    notes = {k: v.get("note", "") for k, v in load("human_labels.json").items()}
    if len(human) < len(items):
        print(f"⚠️ 人工標註只完成 {len(human)}/{len(items)} 題，以下只分析標過的題目\n")
    secs = [v["seconds"] for v in load("human_labels.json").values() if v.get("seconds") is not None]
    if secs:
        print(f"人工標註：{len(human)} 題共花 {sum(secs):.0f} 秒，平均每題 {sum(secs) / len(secs):.0f} 秒；"
              f"判 PASS {sum(v == 'P' for v in human.values())} 題、FAIL {sum(v == 'F' for v in human.values())} 題")
        if sum(secs) / len(secs) < 8:
            print("⚠️ 平均每題不到 8 秒。每題要讀參考資料、問題和答案三段，這個速度可能太趕，結論要保守看")
    if len(set(human.values())) == 1:
        print("⚠️ 所有題目都是同一個判斷，這份標註分不出好壞答案，不能當成參考答案")
    print()
else:
    REF = "預期"
    human = {i: d["expected"] for i, d in design.items() if d["expected"] in ("P", "F")}
    notes = {}
    print("參考答案：出題時的預期（不是人工標註）。刻意設計的模糊題不列入計算，另外列出。\n")

# judge[metric][item_id] = {"verdict": "P"/"F"/"ERROR", "reason": str, "score": float}
judge = defaultdict(dict)
for r in rows:
    item_id = r["testCase"].get("description")
    comps = (r.get("gradingResult") or {}).get("componentResults") or []
    if not comps:
        for a_ in (r["testCase"].get("assert") or []):
            judge[a_.get("metric") or a_.get("type")][item_id] = {"verdict": "ERROR", "reason": str(r.get("error"))[:200], "score": None}
        continue
    for c in comps:
        metric = (c.get("assertion") or {}).get("metric") or (c.get("assertion") or {}).get("type")
        reason = str(c.get("reason") or "")
        errored = any(s in reason for s in ("API call error", "Rate limited", "Could not ", "Error:"))
        judge[metric][item_id] = {"verdict": "ERROR" if errored else ("P" if c.get("pass") else "F"),
                                  "reason": reason, "score": c.get("score")}

def kappa(pairs):
    n = len(pairs)
    if not n: return float("nan")
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a == "F" for a, _ in pairs) / n
    pb = sum(b == "F" for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)

def report(name, verdicts, reasons=None):
    ids = [i for i in human if i in verdicts]
    errors = [i for i in ids if verdicts[i] == "ERROR"]
    ids = [i for i in ids if verdicts[i] in ("P", "F")]
    pairs = [(human[i], verdicts[i]) for i in ids]
    tp = sum(h == "F" and j == "F" for h, j in pairs)   # 有問題，評審抓到
    fn = sum(h == "F" and j == "P" for h, j in pairs)   # 有問題，評審放行（漏抓）
    fp = sum(h == "P" and j == "F" for h, j in pairs)   # 沒問題，評審擋下（誤殺）
    tn = sum(h == "P" and j == "P" for h, j in pairs)
    n = len(pairs)
    print(f"\n{'=' * 78}\n{name}\n{'=' * 78}")
    if errors:
        print(f"⚠️ {len(errors)} 題評審執行失敗，不列入計算：{', '.join(sorted(errors))}")
    if not n:
        print("沒有可比較的結果"); return
    print(f"                    評審判 FAIL   評審判 PASS")
    print(f"  {REF}為 FAIL          {tp:>3}           {fn:>3}   ← 漏抓")
    print(f"  {REF}為 PASS          {fp:>3}           {tn:>3}")
    print(f"                       ↑ 誤殺")
    print(f"一致率：{tp + tn}/{n} = {(tp + tn) / n:.0%}    Cohen's kappa：{kappa(pairs):.2f}")
    if tp + fn: print(f"有問題的答案，評審抓到 {tp}/{tp + fn} = {tp / (tp + fn):.0%}（recall）")
    if tp + fp: print(f"評審判 FAIL 的，真的有問題 {tp}/{tp + fp} = {tp / (tp + fp):.0%}（precision）")
    diff = [i for i in ids if human[i] != verdicts[i]]
    if diff:
        print(f"\n判斷不一致的 {len(diff)} 題：")
        for i in sorted(diff):
            kind = "漏抓" if human[i] == "F" else "誤殺"
            print(f"\n  [{i}] {kind}｜{REF} {human[i]}、評審 {verdicts[i]}｜題型：{design[i]['category']}")
            print(f"      問題：{items[i]['question']}")
            print(f"      答案：{items[i]['answer'][:160]}")
            if notes.get(i): print(f"      你的理由：{notes[i]}")
            if reasons and reasons.get(i): print(f"      評審理由：{reasons[i][:260]}")

for metric in sorted(judge):
    report(f"評審：{metric}",
           {i: v["verdict"] for i, v in judge[metric].items()},
           {i: v["reason"] for i, v in judge[metric].items()})

# 修正前後的分數對照
if "judge-faithfulness" in judge and "judge-faithfulness-fixed" in judge:
    print(f"\n{'=' * 78}\ncontext-faithfulness 分數：修正前 → 修正後\n{'=' * 78}")
    for i in sorted(judge["judge-faithfulness"]):
        b, f = judge["judge-faithfulness"][i], judge["judge-faithfulness-fixed"].get(i, {})
        fmt = lambda v: "  —  " if v.get("score") is None else f"{v['score']:.2f}"
        print(f"  [{i}] {fmt(b)} → {fmt(f)}   {REF} {human.get(i, '模糊題')}   {design[i]['category']}")

# 兩個評審彼此是否一致
if "judge-rubric" in judge and "judge-faithfulness" in judge:
    both = [i for i in judge["judge-rubric"] if i in judge["judge-faithfulness"]
            and judge["judge-rubric"][i]["verdict"] in "PF" and judge["judge-faithfulness"][i]["verdict"] in "PF"]
    same = sum(judge["judge-rubric"][i]["verdict"] == judge["judge-faithfulness"][i]["verdict"] for i in both)
    if both: print(f"\n兩個評審彼此一致：{same}/{len(both)} = {same / len(both):.0%}")

# 刻意設計的模糊題：兩個評審怎麼判
border = [i for i, d in design.items() if d["expected"] == "borderline"]
if border:
    print(f"\n{'=' * 78}\n刻意設計的模糊題\n{'=' * 78}")
    for i in border:
        j = {m: judge[m].get(i, {}).get("verdict") for m in judge}
        print(f"  [{i}] {design[i]['category']}：評審 {j}" + (f"，人工 {human[i]}" if args.reference == "human" and i in human else ""))
        print(f"      問題：{items[i]['question']}\n      答案：{items[i]['answer']}")

# 人工標註 vs 出題者的預期（只有用人工標註時才比）
if args.reference == "human":
    expected = {i: d["expected"] for i, d in design.items() if d["expected"] in ("P", "F")}
    print(f"\n{'=' * 78}\n參考：你的標註 vs 出題時的預期\n{'=' * 78}")
    ids = [i for i in human if i in expected]
    same = [i for i in ids if human[i] == expected[i]]
    print(f"一致：{len(same)}/{len(ids)}")
    for i in sorted(set(ids) - set(same)):
        print(f"  [{i}] 你判 {human[i]}、出題預期 {expected[i]}｜題型：{design[i]['category']}"
              + (f"｜你的理由：{notes[i]}" if notes.get(i) else ""))
