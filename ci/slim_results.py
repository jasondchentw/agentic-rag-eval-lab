"""把 promptfoo 的結果檔瘦身成可以放進版本庫的「證據檔」。

promptfoo 的 results.json 很大，還帶著本機路徑、提示全文、設定和執行環境，所以沒有放進版本庫。
這支程式只留下核對 README 數字需要的欄位，結構和原檔相同（results.results[]），
所以各實驗的整理腳本邏輯可以直接套用：

  provider.label、vars、testCase.description / metadata、
  response.output / metadata / tokenUsage、success、error、
  gradingResult.componentResults[].pass / score / reason / assertion.type / assertion.metric

--verdicts-only：連題目和輸出都不留，只留判定。p6 的攻擊題目是 promptfoo 遠端產生的，
原本就沒有放進版本庫（p6/redteam.yaml），所以它的證據檔只留判定。

用法：python3 ci/slim_results.py            照下面的清單全部重做
      python3 ci/slim_results.py 來源 目的   只做一個檔
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JOBS = [  # (來源, 目的, 只留判定)
    ("p4/results.json", "p4/evidence.json", False),
    ("p5/results.json", "p5/evidence.json", False),
    ("p6/results.json", "p6/evidence.json", True),
    ("p6/results-indirect.json", "p6/evidence.indirect.json", True),
    ("p7/results.json", "p7/evidence.json", False),
    ("p7/results.v1.json", "p7/evidence.v1.json", False),
    ("p8/results.rag.json", "p8/evidence.rag.json", False),
    ("p9/results.json", "p9/evidence.json", False),
    ("p9/results.fixed.json", "p9/evidence.fixed.json", False),
    ("p11/results.rag.json", "p11/evidence.rag.json", False),
    ("p12/results.json", "p12/evidence.json", False),
    ("p13/results.json", "p13/evidence.json", False),
]
REASON_MAX = 300

def slim_row(r, verdicts_only):
    resp = r.get("response") or {}
    tc = r.get("testCase") or {}
    out = {"provider": {"label": (r.get("provider") or {}).get("label")},
           "success": bool(r.get("success")),
           "testCase": {"metadata": tc.get("metadata") or {}}}
    if r.get("error"):
        out["error"] = "（有錯誤訊息，內容未保留）" if verdicts_only else str(r["error"])[:REASON_MAX]
    comps = (r.get("gradingResult") or {}).get("componentResults")
    if comps is not None:
        out["gradingResult"] = {"componentResults": [
            {"pass": bool(c.get("pass")), "score": c.get("score"),
             **({} if verdicts_only else {"reason": str(c.get("reason") or "")[:REASON_MAX]}),
             "assertion": {k: (c.get("assertion") or {}).get(k) for k in ("type", "metric") if (c.get("assertion") or {}).get(k)}}
            for c in comps]}
    if verdicts_only:
        return out
    out["vars"] = r.get("vars") or {}
    out["testCase"]["description"] = tc.get("description")
    usage = resp.get("tokenUsage") or {}
    out["response"] = {"output": resp.get("output"), "metadata": resp.get("metadata") or {},
                       "tokenUsage": {k: usage[k] for k in ("prompt", "completion") if k in usage}}
    return out

def slim(src, dst, verdicts_only=False):
    rows = json.load(open(src, encoding="utf-8"))["results"]["results"]
    data = {"source": os.path.basename(src), "rows": len(rows), "verdicts_only": verdicts_only,
            "results": {"results": [slim_row(r, verdicts_only) for r in rows]}}
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    return len(rows), os.path.getsize(src), os.path.getsize(dst)

if __name__ == "__main__":
    jobs = [(sys.argv[1], sys.argv[2], "--verdicts-only" in sys.argv)] if len(sys.argv) >= 3 else \
           [(os.path.join(ROOT, s), os.path.join(ROOT, d), v) for s, d, v in JOBS]
    for src, dst, v in jobs:
        if not os.path.exists(src):
            print(f"略過（找不到來源）：{os.path.relpath(src, ROOT)}")
            continue
        n, a, b = slim(src, dst, v)
        print(f"{os.path.relpath(dst, ROOT)}：{n} 筆，{a / 1024:.0f} KB → {b / 1024:.0f} KB" + ("（只留判定）" if v else ""))
