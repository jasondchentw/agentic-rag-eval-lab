"""P13 測試產生器：沿用 p11 的 24 題，每題三項檢查"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

def create_tests():
    questions = json.load(open(os.path.join(HERE, "..", "p11", "questions.json"), encoding="utf-8"))
    return [{
        "description": f"[{q['set']}][{q['kind']}] {q['query']}",
        "vars": {"query": q["query"]},
        "metadata": {"id": q["id"], "set": q["set"], "kind": q["kind"], "gold": q["gold"]},
        "assert": [
            {"type": "javascript", "value": "file://checks.js:decision", "config": {"gold": q["gold"]}, "metric": "回答與出處"},
            {"type": "javascript", "value": "file://checks.js:language", "metric": "語言"},
            {"type": "javascript", "value": "file://checks.js:singleParagraph", "metric": "單段"},
        ],
    } for q in questions]
