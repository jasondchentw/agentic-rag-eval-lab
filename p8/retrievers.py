"""P8：三種檢索器，包成 promptfoo 的 Python provider。
  config.mode = "bm25"     關鍵字比對（跟 P1 同一種方法，斷詞改得比較乾淨）
  config.mode = "semantic" 語意搜尋：把文字轉成向量，比的是意思接不接近
  config.mode = "hybrid"   混合：兩種排名用 RRF 合併

語意搜尋有一個 BM25 沒有的問題：它永遠找得到「最接近」的文件，就算根本不相關。
所以需要一個相似度門檻，低於門檻就回答 NONE。門檻由 tune_threshold.py 用開發題決定。

向量來源：本機的 Ollama（預設模型 all-minilm），不需要 API key。
算過的向量會存在 embeddings_cache.json，之後重跑不需要 Ollama。
"""
import hashlib, json, os, re, urllib.error, urllib.request

import numpy as np
from rank_bm25 import BM25Okapi

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = json.load(open(os.path.join(HERE, "corpus.json"), encoding="utf-8"))
IDS = list(CORPUS)

# ---------- BM25 ----------
STOP = set("a an and are as at be by can do does for from has have how i if in is it me my of on or "
           "the there this to we what when where will with you your".split())

def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]

BM25 = BM25Okapi([tokenize(CORPUS[i]) for i in IDS])

def bm25_ranked(query):
    """回傳 [(doc_id, score)]，只留分數大於 0 的（完全沒有共同字就不算命中）"""
    scores = BM25.get_scores(tokenize(query))
    return [(i, float(s)) for s, i in sorted(zip(scores, IDS), reverse=True) if s > 0]

# ---------- 向量 ----------
EMBEDDER = os.environ.get("P8_EMBEDDER", "ollama")          # "fake" 只用來測試流程，不代表真實效果
MODEL = "fake-trigram" if EMBEDDER == "fake" else os.environ.get("P8_EMBED_MODEL", "all-minilm")
CACHE_PATH = os.path.join(HERE, "embeddings_cache.json")

def _key(text):
    return f"{MODEL}:{hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]}"

def _fake(text, dim=256):
    v = np.zeros(dim)
    t = f"  {text.lower()}  "
    for i in range(len(t) - 2):
        v[int(hashlib.md5(t[i:i + 3].encode()).hexdigest(), 16) % dim] += 1
    return v.tolist()

def _ollama(texts):
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    if not host.startswith("http"):
        host = "http://" + host
    def post(path, payload):
        req = urllib.request.Request(host + path, data=json.dumps(payload).encode(),
                                     headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())
    try:
        try:
            return post("/api/embed", {"model": MODEL, "input": texts})["embeddings"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            body = e.read().decode(errors="replace")
            if "model" in body.lower():                      # 模型還沒下載
                raise RuntimeError(f"Ollama 找不到模型 {MODEL}，請先執行：ollama pull {MODEL}")
            # 舊版 Ollama 沒有 /api/embed，改用舊的 API 一筆一筆算
            return [post("/api/embeddings", {"model": MODEL, "prompt": t})["embedding"] for t in texts]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Ollama 回應錯誤 {e.code}：{e.read().decode(errors='replace')[:200]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"連不上 Ollama（{host}）：{e.reason}。請確認 Ollama 有在執行（ollama serve）")

def embed(texts):
    """回傳正規化後的向量（每列一筆）。沒算過的才會去問 Ollama。"""
    cache = json.load(open(CACHE_PATH, encoding="utf-8")) if os.path.exists(CACHE_PATH) else {}
    missing = [t for t in dict.fromkeys(texts) if _key(t) not in cache]
    if missing:
        vectors = [_fake(t) for t in missing] if EMBEDDER == "fake" else _ollama(missing)
        for t, v in zip(missing, vectors):
            cache[_key(t)] = [round(float(x), 5) for x in v]
        tmp = f"{CACHE_PATH}.{os.getpid()}.tmp"
        json.dump(cache, open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, CACHE_PATH)                          # 原子性寫入，避免多個行程同時寫壞檔案
    m = np.array([cache[_key(t)] for t in texts], dtype=float)
    return m / np.linalg.norm(m, axis=1, keepdims=True)

_DOC_VECS = None
def semantic_ranked(query):
    """回傳 [(doc_id, cosine 相似度)]，所有文件由高到低"""
    global _DOC_VECS
    if _DOC_VECS is None:
        _DOC_VECS = embed([CORPUS[i] for i in IDS])
    sims = _DOC_VECS @ embed([query])[0]
    return sorted(zip(IDS, (float(s) for s in sims)), key=lambda x: -x[1])

# ---------- 三種檢索器 ----------
def retrieve(query, mode, threshold=None):
    """回傳 (doc_id 或 "NONE", 細節)"""
    if mode == "bm25":
        bm = bm25_ranked(query)
        return (bm[0][0] if bm else "NONE"), {"bm25_top": bm[:1]}
    sem = semantic_ranked(query)
    top_id, top_sim = sem[0]
    if mode == "semantic":
        return (top_id if top_sim >= threshold else "NONE"), {"sim": round(top_sim, 3), "nearest": top_id}
    if mode == "hybrid":
        bm = bm25_ranked(query)
        if not bm and top_sim < threshold:                   # 兩種方法都沒把握才放棄
            return "NONE", {"sim": round(top_sim, 3), "nearest": top_id, "bm25_hits": 0}
        fused = {}
        for rank, (doc, _) in enumerate(bm, 1):
            fused[doc] = fused.get(doc, 0) + 1 / (60 + rank)  # Reciprocal Rank Fusion
        for rank, (doc, _) in enumerate(sem, 1):
            fused[doc] = fused.get(doc, 0) + 1 / (60 + rank)
        best = max(fused, key=fused.get)
        return best, {"sim": round(top_sim, 3), "nearest": top_id, "bm25_hits": len(bm)}
    raise ValueError(f"unknown mode {mode}")

def load_threshold(mode):
    path = os.path.join(HERE, "threshold.json")
    if not os.path.exists(path):
        raise RuntimeError("找不到 threshold.json，請先執行 tune_threshold.py")
    t = json.load(open(path, encoding="utf-8"))
    if t.get("model") != MODEL:
        raise RuntimeError(f"threshold.json 是用模型 {t.get('model')} 調的，現在是 {MODEL}，請重新執行 tune_threshold.py")
    return t[mode]

def call_api(prompt, options, context):
    cfg = options.get("config", {})
    mode = cfg.get("mode", "bm25")
    try:
        threshold = None if mode == "bm25" else cfg.get("threshold", None)
        if mode != "bm25" and threshold is None:
            threshold = load_threshold(mode)
        doc, detail = retrieve(prompt, mode, threshold)
        return {"output": doc, "metadata": {**detail, "threshold": threshold}}
    except Exception as e:
        return {"error": str(e)}
