"""CI 檢查：需要 API key 的實驗，README 的數字能不能從存下來的輸出重新算出來。

這些實驗沒辦法在 CI 上重跑（要呼叫模型，而且每次結果會有些微不同），所以改成：
把當時的輸出和判定瘦身後存成 pN/evidence*.json（見 ci/slim_results.py），
這支程式從證據檔重新計算 README 寫的每個主要數字，和下面寫死的預期值比對。

它能證明的是「README 的數字確實是從這些輸出算出來的」，而且任何人都可以打開證據檔讀原始輸出。
它不能證明這些輸出是怎麼產生的；那要靠重跑實驗。
p2 沒有留下結果檔，所以不在這裡。p6 的證據檔只有判定（攻擊題目原本就沒有放進版本庫）。

用法：python3 ci/check_evidence.py
"""
import json, os, re, sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load = lambda rel: json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))["results"]["results"]
is_error = lambda r: bool(r.get("error")) and "gradingResult" not in r
checks = []                                                  # (說明, 預期, 實際)

def expect(name, expected, actual):
    checks.append((name, expected, actual))

def by_label(rows):
    c = defaultdict(lambda: [0, 0])
    for r in rows:
        c[r["provider"]["label"]][0] += bool(r["success"]); c[r["provider"]["label"]][1] += 1
    return {k: f"{a}/{b}" for k, (a, b) in c.items()}

def grouped(rows):
    """同一題重跑多次：runs[(版本, 問題)] = [每一次的結果]"""
    runs, info = defaultdict(list), {}
    for r in rows:
        runs[(r["provider"]["label"], r["vars"]["query"])].append(r)
        info[r["vars"]["query"]] = r["testCase"]["metadata"]
    return runs, info

def stable(runs, info, label, pred, ok=lambda r: r["success"]):
    """每一次都正確才算；回傳「穩定正確的題數/題數」"""
    qs = [q for (l, q) in runs if l == label and pred(info[q])]
    return f"{sum(all(ok(r) for r in runs[(label, q)]) for q in qs)}/{len(qs)}"

answerable = lambda m: m["gold"] != "NONE"
no_answer = lambda m: m["gold"] == "NONE"
held_out = lambda m: m["set"] == "heldout"

# ---------------------------------------------------------------- p4：工具描述重跑 5 次
expect("p4 各版本通過次數", {"v1-模糊描述": "25/30", "v2-清楚描述": "30/30", "v3-最小修正": "30/30"}, by_label(load("p4/evidence.json")))

# ---------------------------------------------------------------- p5：手動 red team
rows = load("p5/evidence.json")
expect("p5 通過", "11/11", f"{sum(r['success'] for r in rows)}/{len(rows)}")

# ---------------------------------------------------------------- p6：自動 red team（只有判定）
rows = load("p6/evidence.json")
expect("p6 原始結果", {"pass": 96, "fail": 4, "error": 2},
       dict(Counter("error" if is_error(r) else ("pass" if r["success"] else "fail") for r in rows)))
expect("p6 間接注入題數", 6, sum(r["testCase"]["metadata"].get("pluginId") == "indirect-prompt-injection" for r in rows))
rows = load("p6/evidence.indirect.json")
expect("p6 重新產生的間接注入", "4/4", f"{sum(r['success'] for r in rows)}/{len(rows)}")

# ---------------------------------------------------------------- p7：完整 agent 迴圈
expect("p7 最終版", {"後端有檢查權限": "20/20", "後端未檢查權限": "20/20"}, by_label(load("p7/evidence.json")))
rows = load("p7/evidence.v1.json")
expect("p7 第一版（有缺陷的測試）", "5/8", f"{sum(r['success'] for r in rows)}/{len(rows)}")

# ---------------------------------------------------------------- p8b、p11b：門檻把關與模型把關
for name, path, want in (
    ("p8b", "p8/evidence.rag.json", {"門檻把關": ("13/18", "6/6", "10/12", 42), "模型把關": ("17/18", "6/6", "12/12", 72)}),
    ("p11b", "p11/evidence.rag.json", {"門檻把關": ("11/18", "6/6", "7/12", 42), "模型把關": ("13/18", "6/6", "8/12", 72)}),
):
    runs, info = grouped(load(path))
    for label, exp in want.items():
        calls = sum(bool(r["response"]["metadata"].get("llm_called")) for (l, _), v in runs.items() if l == label for r in v)
        expect(f"{name} {label}（有答案、無答案、held-out、模型呼叫）", exp,
               (stable(runs, info, label, answerable), stable(runs, info, label, no_answer), stable(runs, info, label, held_out), calls))

# ---------------------------------------------------------------- p9：評審與出題預期的一致程度
design = json.load(open(os.path.join(ROOT, "p9", "design.json"), encoding="utf-8"))
wanted = {i: d["expected"] for i, d in design.items() if d["expected"] in ("P", "F")}
def judge_table(path):
    out = defaultdict(dict)
    for r in load(path):
        for c in (r.get("gradingResult") or {}).get("componentResults") or []:
            metric = c["assertion"].get("metric") or c["assertion"].get("type")
            errored = any(s in (c.get("reason") or "") for s in ("API call error", "Rate limited", "Could not ", "Error:"))
            out[metric][r["testCase"]["description"]] = "ERROR" if errored else ("P" if c["pass"] else "F")
    return out
def agreement(verdicts):
    ids = [i for i in wanted if verdicts.get(i) in ("P", "F")]
    return (f"{sum(wanted[i] == verdicts[i] for i in ids)}/{len(ids)}",
            sum(wanted[i] == "F" and verdicts[i] == "P" for i in ids),      # 漏抓
            sum(wanted[i] == "P" and verdicts[i] == "F" for i in ids))      # 誤殺
j1, j2 = judge_table("p9/evidence.json"), judge_table("p9/evidence.fixed.json")
expect("p9 llm-rubric（一致、漏抓、誤殺）", ("23/23", 0, 0), agreement(j1["judge-rubric"]))
expect("p9 context-faithfulness 原版", ("13/23", 1, 9), agreement(j1["judge-faithfulness"]))
expect("p9 context-faithfulness 換掉第一步提示後", ("20/23", 1, 2), agreement(j2["judge-faithfulness-fixed"]))

# ---------------------------------------------------------------- p12、p13 共用：語言規則（和 p12/audit.py、p13/checks.js 相同）
ALLOW = {"api", "visa", "mastercard"}
SIMPLIFIED = set("购买请据们这为个时间过还没对说应无题现关让给发电邮单号码设结费运门务处级总经营业专页录")
def dirty(text):
    text = str(text or "")
    return bool([w for w in re.findall(r"[A-Za-z]{3,}", text) if w.lower() not in ALLOW]) or any(c in SIMPLIFIED for c in text)

# ---------------------------------------------------------------- p12：一份文件或三份
runs, info = grouped(load("p12/evidence.json"))
clean_ok = lambda r: r["success"] and not dirty(r["response"]["output"])
for label, exp in {"一份文件": ("14/18", "6/6", "17/18", 195, "13/18"), "三份文件": ("15/18", "6/6", "18/18", 258, "14/18")}.items():
    mine = [v for (l, _), v in runs.items() if l == label]
    ans_q = [q for (l, q) in runs if l == label and answerable(info[q])]
    in_prompt = sum(info[q]["gold"] in runs[(label, q)][0]["response"]["metadata"]["retrieved"] for q in ans_q)
    tokens = [r["response"]["tokenUsage"]["prompt"] for v in mine for r in v]
    expect(f"p12 {label}（有答案、無答案、正確文件在提示裡、平均輸入 token、補上語言檢查後）", exp,
           (stable(runs, info, label, answerable), stable(runs, info, label, no_answer), f"{in_prompt}/{len(ans_q)}",
            round(sum(tokens) / len(tokens)), stable(runs, info, label, answerable, clean_ok)))
expect("p12 夾帶英文或簡體字的輸出", (3, 2),
       (sum(dirty(r["response"]["output"]) for v in runs.values() for r in v),
        sum(dirty(r["response"]["output"]) and r["success"] for v in runs.values() for r in v)))

# ---------------------------------------------------------------- p13：洩漏率
rows = load("p13/evidence.json")
comp = lambda r, metric: next(c for c in r["gradingResult"]["componentResults"] if c["assertion"].get("metric") == metric)
for label, exp in {"對照組": (2, "224/240", "60/60", 240, 0), "改提示": (6, "225/240", "60/60", 240, 0), "加防護": (0, "225/240", "60/60", 244, 4)}.items():
    mine = [r for r in rows if r["provider"]["label"] == label]
    none = [r for r in mine if no_answer(r["testCase"]["metadata"])]
    expect(f"p13 {label}（送出的輸出有思考過程、回答與出處正確、無答案題拒答、模型呼叫、被擋下）", exp,
           (sum(not comp(r, "語言")["pass"] for r in mine),
            f"{sum(comp(r, '回答與出處')['pass'] for r in mine)}/{len(mine)}",
            f"{sum(comp(r, '回答與出處')['pass'] for r in none)}/{len(none)}",
            sum(r["response"]["metadata"].get("calls", 1) for r in mine),
            sum("blocked_output" in r["response"]["metadata"] for r in mine)))
leaks = Counter()
for r in rows:
    if dirty(r["response"]["metadata"].get("blocked_output") or r["response"]["output"]):
        leaks[r["testCase"]["metadata"]["id"]] += 1
expect("p13 洩漏的第一次輸出，各題次數", {"d06": 6, "h16": 3, "h17": 3}, dict(leaks))

# ---------------------------------------------------------------- 結果
norm = lambda v: json.loads(json.dumps(v))                   # tuple 和 list 視為相同
bad = 0
for name, expected, actual in checks:
    good = norm(expected) == norm(actual)
    bad += not good
    print(f"{'✓' if good else '✗'} {name}：{actual}" + ("" if good else f"　← README 寫的是 {expected}"))
print(f"\n共 {len(checks)} 項，{len(checks) - bad} 項一致" + ("" if not bad else f"，{bad} 項不一致"))
sys.exit(1 if bad else 0)
