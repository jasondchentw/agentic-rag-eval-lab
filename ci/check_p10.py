"""CI 檢查：README 裡 P10 的數字能不能重現。
P10 的資料集刻意放了會讓檢查判錯的案例，所以不能用「全部通過」當標準，
而是檢查兩版檢查與預期判斷的一致數、漏抓數、誤殺數，是否跟 README 的表格一樣。
用法：python3 ci/check_p10.py p10/results.json
"""
import json, os, sys

EXPECTED = {            # 版本: (一致, 漏抓, 誤殺) —— 對應 README 的 p10 表格「合計」列
    "v1": (81, 2, 7),
    "v2": (88, 0, 2),
}
TOTAL = 90              # 18 筆回答 × 5 項檢查

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
want = {it["id"]: it["expected"] for it in json.load(open(os.path.join(root, "p10", "dataset.json"), encoding="utf-8"))}
rows = json.load(open(sys.argv[1], encoding="utf-8"))["results"]["results"]
errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if errors:
    sys.exit(f"測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")

actual = {v: [0, 0, 0] for v in EXPECTED}
seen = 0
for r in rows:
    for c in r["gradingResult"]["componentResults"]:
        ver, check = c["assertion"]["metric"].split("_", 1)
        exp, got = want[r["vars"]["id"]][check], "PASS" if c["pass"] else "FAIL"
        actual[ver][0 if exp == got else 1 if exp == "FAIL" else 2] += 1
        seen += 1

ok = seen == TOTAL * len(EXPECTED)
if not ok:
    print(f"✗ 判斷數量不對：預期 {TOTAL * len(EXPECTED)}，實際 {seen}")
for ver, exp in EXPECTED.items():
    got = tuple(actual[ver])
    ok &= got == exp
    print(f"{'✓' if got == exp else '✗'} {ver} 預期 一致 {exp[0]}/{TOTAL}、漏抓 {exp[1]}、誤殺 {exp[2]}；實際 一致 {got[0]}/{TOTAL}、漏抓 {got[1]}、誤殺 {got[2]}")
sys.exit(0 if ok else 1)
