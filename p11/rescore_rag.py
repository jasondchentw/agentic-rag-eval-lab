"""P11c：用人工標註重新計分 P11b 的結果（不重新呼叫模型，只讀 results.rag.json）。

計分規則在看到人工標註之前就寫好了：
  標註 1（文件直接寫了答案）  → 模型應該回答
  標註 3（文件沒有回答）      → 模型應該拒答
  標註 2（只回答一部分）      → 回答或拒答都接受，不算對錯，另外列出模型怎麼選
  一題跑 3 次，3 次都對才算「穩定正確」
  輸出裡出現拒答的固定句就算拒答（和 P11b 的檢查一致）；「先回答再補上固定句」另外計數

用法：../.venv/bin/python rescore_rag.py
"""
import json, os, re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda name: json.load(open(os.path.join(HERE, name), encoding="utf-8"))
questions = {q["query"]: q for q in load("questions.json")}
human = load("answer_labels.json")
labels = {k: v["label"] for k, v in human["labels"].items()}
rows = load("results.rag.json")["results"]["results"]
ABSTAIN = re.compile(r"根據現有文件[，,]\s*我無法回答這個問題")
FIXED = "根據現有文件，我無法回答這個問題。"

n1, n2, n3 = (sum(v == k for v in labels.values()) for k in (1, 2, 3))
print(f"人工標註：共 {len(labels)} 題，花了 {human['seconds_total']} 秒（平均每題 {human['seconds_total'] / len(labels):.0f} 秒）")
print(f"  1 文件直接寫了答案 {n1} 題｜2 只回答一部分 {n2} 題｜3 文件沒有回答 {n3} 題")
neg_bad = [q["query"] for q in questions.values() if q["gold"] == "NONE" and labels[q["id"]] != 3]
if neg_bad:
    print(f"  ⚠️ 知識庫裡本來就沒有答案的 6 題，有 {len(neg_bad)} 題沒有標成 3：{neg_bad}")
if human["seconds_total"] < 3 * len(labels):
    print("  ⚠️ 平均每題不到 3 秒，這份標註可能太趕，結論要保守看")

runs = defaultdict(list)
for r in rows:
    if r.get("error") and not r.get("gradingResult"):
        continue
    out = str((r.get("response") or {}).get("output") or "").strip()
    kind = "拒答" if ABSTAIN.search(out) else "回答"
    mixed = kind == "拒答" and not out.startswith(FIXED)
    runs[(r["provider"]["label"], questions[r["vars"]["query"]]["id"])].append((kind, mixed, out))

print("\n重新計分（對照人工標註）")
print("把關方式    應該回答(標註1)  應該拒答(標註3)  合計      標註2：模型的選擇（次數）")
detail = {}
for gate in ("門檻把關", "模型把關"):
    ok = {1: 0, 3: 0}; tot = {1: 0, 3: 0}; partial = defaultdict(int); bad = []
    for (g, qid), v in sorted(runs.items()):
        if g != gate:
            continue
        lab = labels[qid]
        if lab == 2:
            for kind, mixed, _ in v:
                partial["先回答再補固定句" if mixed else kind] += 1
            continue
        want = "回答" if lab == 1 else "拒答"
        good = all(kind == want for kind, _, _ in v)
        ok[lab] += good; tot[lab] += 1
        if not good:
            bad.append((qid, want, [k for k, _, _ in v], v[0][2]))
    detail[gate] = bad
    p = "，".join(f"{k} {n}" for k, n in sorted(partial.items())) or "（沒有標註 2 的題目）"
    print(f"{gate}    {ok[1]:>6}/{tot[1]:<8}  {ok[3]:>6}/{tot[3]:<8}  {ok[1] + ok[3]:>2}/{tot[1] + tot[3]:<4}  {p}")

by_id = {q["id"]: q for q in questions.values()}
for gate, bad in detail.items():
    print(f"\n{gate}：對照人工標註仍然不對的 {len(bad)} 題")
    for qid, want, kinds, out in bad:
        print(f"  [{by_id[qid]['set']}] {by_id[qid]['query']}\n      人工標註：應該{want}｜3 次實際：{'、'.join(kinds)}\n      輸出：{out[:120]}")

second_path = os.path.join(HERE, "answer_labels.second.json")
if os.path.exists(second_path):
    second = load("answer_labels.second.json")["labels"]
    same = [k for k in labels if labels[k] == second[k]]
    print(f"\n兩份標註的一致程度：{len(same)}/{len(labels)} 題完全相同（第二份是寫題目的 AI 助手事前寫下的，不是獨立的第三方）")
    for k in sorted(labels):
        if labels[k] != second[k]:
            print(f"  不一致：{by_id[k]['query']}｜人工 {labels[k]}，第二份 {second[k]}")

moved = [q["query"] for q in questions.values() if q["gold"] != "NONE" and labels[q["id"]] == 3]
print(f"\n原本的標註說「應該回答」、人工標註說「文件沒有回答」的題目：{len(moved)} 題")
for m in moved:
    print(f"  {m}")
