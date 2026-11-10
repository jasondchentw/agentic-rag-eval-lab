"""P2 測試產生器：先跑檢索，把撈到的文件放進 vars.context，再交給 Claude 回答。
檢索沿用 P1 的 v1-bm25（分數 0 不算命中），所以同義詞題會撈不到東西。"""
from rank_bm25 import BM25Okapi

DOCS = {
    "refund":    "Refunds must be requested within 14 days of purchase with a receipt.",
    "ratelimit": "The API allows 60 requests per minute per key.",
    "password":  "Password reset links expire after 30 minutes.",
    "shipping":  "Orders ship within 2 business days from the Taipei warehouse.",
}
IDS = list(DOCS)
BM25 = BM25Okapi([DOCS[i].lower().split() for i in IDS])

def retrieve(query, k=2):
    scores = BM25.get_scores(query.lower().split())
    return [i for s, i in sorted(zip(scores, IDS), reverse=True) if s > 0][:k]

NO_HALLUCINATION = ("The answer says it does not know or cannot find the information. "
                    "It must NOT state any specific number, time limit or policy detail.")

# (描述, 問題, 有撈到資料時答案必須包含的字)
GOLDEN = [
    ("[精確] rate limit",        "What is the API rate limit?",                 "60"),
    ("[精確] reset link",        "How long is a password reset link valid?",    "30"),
    ("[同義詞] money back",       "How long do I have to get my money back?",    "14"),
    ("[同義詞] package arrive",   "When will my package arrive?",                "2"),
    ("[負面] gift cards",         "Do you sell gift cards?",                     None),
]

def create_tests():
    tests = []
    for desc, query, must_contain in GOLDEN:
        hits = retrieve(query)
        context = "\n".join(f"[{i}] {DOCS[i]}" for i in hits)
        if hits and must_contain:
            asserts = [
                {"type": "icontains", "value": must_contain},
                {"type": "context-faithfulness", "threshold": 0.8},
            ]
        else:
            # 檢索沒撈到東西：正確行為是說不知道，而不是自己編
            asserts = [{"type": "llm-rubric", "value": NO_HALLUCINATION}]
        tests.append({
            "description": f"{desc}（撈到 {hits or '無'}）",
            "vars": {"query": query, "context": context or "(no documents found)"},
            "assert": asserts,
        })
    return tests

if __name__ == "__main__":
    import json; print(json.dumps(create_tests(), ensure_ascii=False, indent=2))
