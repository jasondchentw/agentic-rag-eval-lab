"""P11b 測試產生器：同一組 24 題，檢查「回答或放棄」的決定"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

def create_tests():
    questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
    return [{
        "description": f"[{q['set']}][{q['kind']}] {q['query']}",
        "vars": {"query": q["query"]},
        "metadata": {"set": q["set"], "kind": q["kind"], "gold": q["gold"]},
        "assert": [{"type": "javascript", "value": "file://rag_check.js:decision",
                    "config": {"gold": q["gold"]}, "metric": "回答或放棄"}],
    } for q in questions]
