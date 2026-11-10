"""P4 品質閘門：讀 promptfoo 的 results.json，算出每個版本的
   (1) 通過率  (2) 每一題重跑 N 次有幾次過（找出不穩定的題目）  (3) 延遲
   然後跟門檻比較，用 exit code 告訴 CI 結果：
     0 = 可以上版
     1 = 品質不合格（通過率低於門檻）→ 找開發
     2 = 測試無效（沒有有效結果，或 ERROR 比例太高）→ 修環境後重跑
用法：python3 gate.py results.json --provider v3-最小修正 --min-pass 0.95 --max-error-rate 0.05
"""
import json, sys, argparse, statistics
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("results")
ap.add_argument("--provider", help="要把關的版本（label）；不給就只顯示報告")
ap.add_argument("--min-pass", type=float, default=0.95, help="通過率門檻，預設 0.95")
ap.add_argument("--max-error-rate", type=float, default=0.05,
                help="ERROR 比例上限，超過就判定測試無效，預設 0.05")
args = ap.parse_args()

rows = json.load(open(args.results))["results"]["results"]
by_provider = defaultdict(list)
for r in rows:
    by_provider[r["provider"].get("label") or r["provider"]["id"]].append(r)

def p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]

summary = {}
for label, rs in by_provider.items():
    errors = [r for r in rs if r.get("error") and not r.get("gradingResult")]
    valid = [r for r in rs if r not in errors]
    passed = sum(r["success"] for r in valid)
    rate = passed / len(valid) if valid else None          # None = 沒有任何有效結果
    error_rate = len(errors) / len(rs)
    lat = [r["latencyMs"] for r in valid if r.get("latencyMs") is not None]
    summary[label] = {"rate": rate, "error_rate": error_rate, "errors": len(errors), "total": len(rs)}
    print(f"\n=== {label} ===")
    if rate is None:
        print(f"沒有有效結果：{len(errors)}/{len(rs)} 筆都是 ERROR")
    else:
        print(f"通過率：{passed}/{len(valid)} = {rate:.0%}"
              + (f"（另有 {len(errors)} 筆 ERROR 不列入，佔 {error_rate:.0%}）" if errors else ""))
    if lat:
        print(f"延遲：平均 {statistics.mean(lat):.0f} ms，p95 {p95(lat):.0f} ms，最慢 {max(lat):.0f} ms")
    per_case = defaultdict(list)
    for r in valid:
        per_case[r["testCase"].get("description") or str(r["vars"])].append(r["success"])
    for desc, results in per_case.items():
        n, k = len(results), sum(results)
        tag = "穩定通過" if k == n else ("穩定失敗" if k == 0 else "⚠️ 不穩定")
        print(f"  {k}/{n}  {tag:6}  {desc}")

if args.provider:
    if args.provider not in summary:
        sys.exit(f"\n找不到版本 {args.provider}，可用的有：{', '.join(summary)}")
    info = summary[args.provider]
    # 先確認這次測試有效，再比通過率
    if info["rate"] is None:
        print(f"\n品質閘門：{args.provider} 測試無效（沒有有效結果，{info['errors']} 筆全部是 ERROR）→ ⚠️ 請修正環境後重跑")
        sys.exit(2)
    if info["error_rate"] > args.max_error_rate:
        print(f"\n品質閘門：{args.provider} 測試無效（ERROR 比例 {info['error_rate']:.0%} 超過上限 "
              f"{args.max_error_rate:.0%}，{info['errors']}/{info['total']} 筆）→ ⚠️ 請修正環境後重跑")
        sys.exit(2)
    ok = info["rate"] >= args.min_pass
    print(f"\n品質閘門：{args.provider} 通過率 {info['rate']:.0%}，門檻 {args.min_pass:.0%} → {'✅ 可以上版' if ok else '❌ 擋下'}")
    sys.exit(0 if ok else 1)
