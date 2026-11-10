"""CI 檢查：README 裡 P11 的數字能不能重現。
P11 的六個檢索器都有答錯的題目，所以不能用「全部通過」當標準，
而是檢查每個版本在開發題、保留題的答對題數，以及回答 NONE 的次數，是否跟 README 的表格一樣。
向量讀自 p11/embeddings_cache.json，CI 上不需要 Ollama。
用法：python3 ci/check_p11.py p11/results.json
"""
import json, sys
from collections import defaultdict

EXPECTED = {                    # 版本: (開發題答對, 保留題答對, 回答 NONE 的次數) —— 對應 README 的 p11 表格
    "bm25-英文斷詞":   (4, 4, 22),
    "bm25-二字切":     (7, 8, 13),
    "bm25-jieba":      (7, 8, 15),
    "語意-all-minilm": (4, 3, 9),
    "語意-bge-m3":     (11, 8, 10),
    "混合搜尋":        (11, 8, 9),
}
PER_SET = 12

rows = json.load(open(sys.argv[1], encoding="utf-8"))["results"]["results"]
errors = [r for r in rows if r.get("error") and not r.get("gradingResult")]
if errors:
    sys.exit(f"測試無效：{len(errors)}/{len(rows)} 筆是 ERROR，例如：{str(errors[0]['error'])[:200]}")

got = defaultdict(lambda: {"dev": 0, "heldout": 0, "none": 0, "n": 0})
for r in rows:
    g = got[r["provider"].get("label")]
    g[r["testCase"]["metadata"]["set"]] += bool(r["success"])
    g["none"] += (r.get("response") or {}).get("output") == "NONE"
    g["n"] += 1

ok = set(got) == set(EXPECTED)
if not ok:
    print(f"✗ 版本不一致：預期 {sorted(EXPECTED)}，實際 {sorted(got)}")
for label, exp in EXPECTED.items():
    g = got[label]
    actual = (g["dev"], g["heldout"], g["none"])
    good = actual == exp and g["n"] == 2 * PER_SET
    ok &= good
    print(f"{'✓' if good else '✗'} {label} 預期 開發題 {exp[0]}/{PER_SET}、保留題 {exp[1]}/{PER_SET}、NONE {exp[2]} 次；"
          f"實際 {actual[0]}/{PER_SET}、{actual[1]}/{PER_SET}、{actual[2]} 次（共 {g['n']} 筆）")
sys.exit(0 if ok else 1)
