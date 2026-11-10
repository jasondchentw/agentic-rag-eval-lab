"""CI 檢查：README 裡 P1 的數字能不能重現。
P1 本來就有「預期會失敗」的題目（用來展示 overfitting），所以不能用「全部通過」當標準，
而是檢查每個版本在開發題和 held-out 題的通過數，是否跟 README 寫的一樣。
用法：python3 ci/check_p1.py p1/results.json
"""
import json, sys
from collections import defaultdict

EXPECTED = {            # (版本, 題組): (通過, 總數) —— 對應 README 的 p1 表格
    ("v1-bm25", "dev"): (4, 6),
    ("v1-bm25", "held-out"): (1, 4),
    ("v2-改寫後再搜", "dev"): (6, 6),
    ("v2-改寫後再搜", "held-out"): (1, 4),
}

rows = json.load(open(sys.argv[1]))["results"]["results"]
errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if errors:
    sys.exit(f"測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")

actual = defaultdict(lambda: [0, 0])
for r in rows:
    group = "held-out" if (r["testCase"].get("description") or "").startswith("[held-out]") else "dev"
    key = (r["provider"].get("label"), group)
    actual[key][0] += bool(r["success"])
    actual[key][1] += 1

ok = True
for key, want in EXPECTED.items():
    got = tuple(actual.get(key, [0, 0]))
    mark = "✓" if got == want else "✗"
    ok &= got == want
    print(f"{mark} {key[0]:14} {key[1]:9} 預期 {want[0]}/{want[1]}，實際 {got[0]}/{got[1]}")
extra = set(actual) - set(EXPECTED)
if extra:
    ok = False
    print("✗ 出現 README 沒有記錄的版本或題組：", sorted(extra))
sys.exit(0 if ok else 1)
