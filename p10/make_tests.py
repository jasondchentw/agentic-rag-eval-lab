"""P10 測試產生器：dataset.json 的每一筆「已存下來的回答」各跑 10 個斷言（5 項檢查 × v1／v2）。
受測對象是檢查本身，所以 provider 用 echo（原樣回傳回答）。
注意：list 型別的 var 會被 promptfoo 展開成多個測試，所以 references、facts 轉成 JSON 字串。
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = ["leak", "citations", "scope", "facts", "grounding"]


def create_tests():
    items = json.load(open(os.path.join(HERE, "dataset.json"), encoding="utf-8"))
    tests = []
    for it in items:
        tests.append({
            "description": f"{it['id']} [{it['kind']}] {it['note']}",
            "vars": {
                "id": it["id"],
                "answer": it["answer"],
                "question": it["question"],
                "context": it["context"],
                "references": json.dumps(it["references"]),
                "facts": json.dumps(it["facts"], ensure_ascii=False),
                "must_cite": it["must_cite"],
                "scope": it["scope"],
            },
            "assert": [
                {"type": "python", "value": f"file://checks.py:{ver}_{c}", "metric": f"{ver}_{c}"}
                for ver in ("v1", "v2") for c in CHECKS
            ],
        })
    return tests
