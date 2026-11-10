"""P12 事後稽核：讀完原始輸出之後，補上兩項原本沒有的檢查，對存下來的結果重新計分。

原本的檢查（topk_check.js）只看「有沒有回答」和「出處對不對」。讀原始輸出時發現，
有幾筆被判為通過的回答裡夾著模型自言自語的英文，其中一筆還先用簡體字回答了一次。
客人會看到整段輸出，所以這些不該算通過。

補上的兩項檢查（都是規則式，寫在看過輸出之後，所以只能說明機制，不是事前定好的標準）：
  1. 夾帶英文：除了知識庫裡本來就有的 API、Visa、Mastercard，不該出現其他英文單字
  2. 簡體字：用一份常見簡體專用字的清單比對（清單不完整，只抓得到常見字）
另外列出「回答之後又補上拒答句」的輸出，這一類規則判不準，只列出來給人看，不改分數。

不重新呼叫模型，只讀 results.json。用法：../.venv/bin/python audit.py | tee audit_output.txt
"""
import json, os, re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "results.json"), encoding="utf-8"))["results"]["results"]
ALLOW = {"api", "visa", "mastercard"}
SIMPLIFIED = set("购买请据们这为个时间过还没对说应无题现关让给发电邮单号码设结费运门务处级总经营业专页录")
REFUSAL = re.compile(r"根據現有文件[，,]\s*我無法回答這個問題")
FIXED = "根據現有文件，我無法回答這個問題。"

def flags(text):
    english = [w for w in re.findall(r"[A-Za-z]{3,}", text) if w.lower() not in ALLOW]
    simplified = sorted({c for c in text if c in SIMPLIFIED})
    mixed = bool(REFUSAL.search(text)) and text.strip() != FIXED
    return english, simplified, mixed

runs = defaultdict(list); info = {}; flagged = []; mixed_only = []
for r in rows:
    if r.get("error") and not r.get("gradingResult"):
        continue
    label, q = r["provider"]["label"], r["vars"]["query"]
    out = str((r.get("response") or {}).get("output") or "")
    english, simplified, mixed = flags(out)
    v1 = bool(r["success"]); v2 = v1 and not english and not simplified
    runs[(label, q)].append((v1, v2)); info[q] = r["testCase"]["metadata"]
    reason = ((r.get("gradingResult") or {}).get("componentResults") or [{}])[0].get("reason", "")
    if english or simplified:
        flagged.append((label, q, v1, reason, len(english), "".join(simplified), out))
    elif mixed:
        mixed_only.append((label, q, v1, reason, out))

labels = [l for l in ("一份文件", "三份文件") if any(k[0] == l for k in runs)]
total = sum(len(v) for v in runs.values())
print(f"共 {total} 筆輸出。夾帶英文或簡體字的有 {len(flagged)} 筆，其中 {sum(f[2] for f in flagged)} 筆原本被判為通過。\n")

def stable(label, pred, idx):
    qs = [q for (l, q) in runs if l == label and pred(info[q])]
    return f"{sum(all(v[idx] for v in runs[(label, q)]) for q in qs)}/{len(qs)}"

print("做法        有答案：原本的檢查 → 補上兩項檢查     無答案：原本 → 補上")
for l in labels:
    a = lambda m: m["gold"] != "NONE"; n = lambda m: m["gold"] == "NONE"
    print(f"{l}        {stable(l, a, 0):>8} → {stable(l, a, 1):<8}                {stable(l, n, 0):>5} → {stable(l, n, 1)}")

print("\n" + "=" * 80 + "\n夾帶英文或簡體字的輸出（全文）\n" + "=" * 80)
for label, q, v1, reason, n_en, simp, out in flagged:
    print(f"\n[{label}] 問題：{q}")
    print(f"原本的判定：{'通過' if v1 else '不通過'}（{reason}）｜英文單字 {n_en} 個" + (f"｜簡體字：{simp}" if simp else ""))
    print("輸出全文：\n    " + out.replace("\n", "\n    "))

print("\n" + "=" * 80 + "\n回答之後又補上拒答句的輸出（規則判不準，只列出，不改分數）\n" + "=" * 80)
for label, q, v1, reason, out in mixed_only:
    print(f"\n[{label}] 問題：{q}\n原本的判定：{'通過' if v1 else '不通過'}（{reason}）\n輸出全文：\n    " + out.replace("\n", "\n    "))
