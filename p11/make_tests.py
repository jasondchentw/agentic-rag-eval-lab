"""P11 測試產生器：把 questions.json 轉成 promptfoo 的測試案例"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))

def create_tests():
    questions = json.load(open(os.path.join(HERE, "questions.json"), encoding="utf-8"))
    return [{
        "description": f"[{q['set']}][{q['kind']}] {q['query']}",
        "vars": {"query": q["query"]},
        "metadata": {"set": q["set"], "kind": q["kind"], "gold": q["gold"]},
        "assert": [{"type": "equals", "value": q["gold"]}],
    } for q in questions]
