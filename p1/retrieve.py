"""promptfoo 的 Python provider：把檢索器包成一個「受測對象」。
config.mode = "bm25"   → 原始版本（第 1 課修好假性通過後的版本）
config.mode = "rewrite" → 先改寫 query 再搜（模擬 agent 換個說法重搜）
"""
from rank_bm25 import BM25Okapi

DOCS = {
    "refund":    "Refunds must be requested within 14 days of purchase with a receipt.",
    "ratelimit": "The API allows 60 requests per minute per key.",
    "password":  "Password reset links expire after 30 minutes.",
    "shipping":  "Orders ship within 2 business days from the Taipei warehouse.",
}
IDS = list(DOCS)
BM25 = BM25Okapi([DOCS[i].lower().split() for i in IDS])

# 模擬 agent 的 query 改寫：把口語說法換成文件裡會出現的詞
REWRITE = {
    "money back": "refunds",
    "package": "orders ship",
    "arrive": "ship",
    "stopped working": "expire",
}

def search(query, k=1):
    scores = BM25.get_scores(query.lower().split())
    ranked = [i for s, i in sorted(zip(scores, IDS), reverse=True) if s > 0]  # 分數 0 不算命中
    return ranked[:k]

def call_api(prompt, options, context):
    mode = options.get("config", {}).get("mode", "bm25")
    query = prompt
    if mode == "rewrite":
        for phrase, repl in REWRITE.items():
            if phrase in query.lower():
                query += " " + repl
    hits = search(query)
    return {"output": ",".join(hits) if hits else "NONE"}
