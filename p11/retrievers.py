"""P11：把 P8 的知識庫和題目逐題翻成繁體中文，其他都不變，看結論還成不成立。

英文有空格，斷詞幾乎不用想；中文沒有空格，「怎麼切」本身就是一個變數。
所以這裡比的東西比 P8 多一層：

  config.mode = "bm25"      關鍵字比對，config.tokenizer 決定怎麼切字
      english  P8 的斷詞原封不動（只認得英數字）
      bigram   每兩個中文字切一段（不需要字典）
      jieba    用 jieba 斷詞（需要 pip install jieba）
  config.mode = "semantic"  語意搜尋，config.model 決定用哪個向量模型
      all-minilm  P8 用的模型，訓練資料以英文為主
      bge-m3      多語言模型
  config.mode = "hybrid"    混合：BM25 和語意兩種排名用 RRF 合併

門檻、混合搜尋要用哪種斷詞和哪個模型，都由 tune_threshold.py 只看開發題決定，
寫在 threshold.json。向量來源是本機的 Ollama，算過的存在 embeddings_cache.json。
"""
import hashlib, json, os, re, urllib.error, urllib.request, warnings

import numpy as np
from rank_bm25 import BM25Okapi

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = json.load(open(os.path.join(HERE, "corpus.json"), encoding="utf-8"))
IDS = list(CORPUS)
MODELS = ["all-minilm", "bge-m3"]

# ---------- 斷詞 ----------
EN_STOP = set("a an and are as at be by can do does for from has have how i if in is it me my of on or "
              "the there this to we what when where will with you your".split())

# 中文的功能詞（沒有實際意義的字詞）。P8 的英文版有停用詞表，中文版也給一份，比較才公平。
ZH_STOP = set("的 了 嗎 呢 吧 啊 我 你 您 他 她 我們 你們 我的 你的 是 有 在 會 要 把 被 跟 和 與 或 也 都 就 還 "
              "可以 能 沒有 有沒有 不 怎麼 如何 什麼 哪裡 哪個 多久 多快 多少 請問 請 這 那 這個 那個 一個 個 "
              "然後 因為 所以 的話 到 從 為 並 後 前 內".split())

CJK = "一-鿿"

def tok_english(text):
    """P8 的斷詞，一個字都沒改：只留英文字母和數字"""
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in EN_STOP]

def tok_bigram(text):
    """英數字照舊；連續的中文字每兩個字切一段（退款須在 → 退款、款須、須在）"""
    out = []
    for run in re.findall(rf"[a-z0-9]+|[{CJK}]+", text.lower()):
        if run[0].isascii() or len(run) == 1:
            out.append(run)
        else:
            out += [run[i:i + 2] for i in range(len(run) - 1)]
    return [t for t in out if t not in ZH_STOP]

_JIEBA = None
def tok_jieba(text):
    """jieba 預設字典。它是以簡體中文為主的字典，遇到繁體詞會用統計模型猜"""
    global _JIEBA
    if _JIEBA is None:
        import logging
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")                  # jieba 在新版 Python 會印 SyntaxWarning
            try:
                import jieba
            except ImportError:
                raise RuntimeError("找不到 jieba，請先執行：../.venv/bin/pip install jieba")
        jieba.setLogLevel(logging.WARNING)
        _JIEBA = jieba
    words = (w.strip().lower() for w in _JIEBA.lcut(text))
    return [w for w in words if re.search(rf"[a-z0-9{CJK}]", w) and w not in ZH_STOP]

TOKENIZERS = {"english": tok_english, "bigram": tok_bigram, "jieba": tok_jieba}

_BM25 = {}
def bm25_ranked(query, tokenizer):
    """回傳 [(doc_id, score)]，只留分數大於 0 的（完全沒有共同的詞就不算命中）"""
    tok = TOKENIZERS[tokenizer]
    if tokenizer not in _BM25:
        _BM25[tokenizer] = BM25Okapi([tok(CORPUS[i]) for i in IDS])
    q = tok(query)
    if not q:
        return []
    scores = _BM25[tokenizer].get_scores(q)
    return [(i, float(s)) for s, i in sorted(zip(scores, IDS), reverse=True) if s > 0]

# ---------- 向量 ----------
EMBEDDER = os.environ.get("P11_EMBEDDER", "ollama")          # "fake" 只用來測試流程，不代表真實效果
CACHE_PATH = os.path.join(HERE, "embeddings_cache.json")

def _key(text, model):
    return f"{model}:{hashlib.sha1(text.encode('utf-8')).hexdigest()[:16]}"

def _fake(text, model):
    dim = 128 + 64 * MODELS.index(model)
    v = np.zeros(dim)
    t = f" {text.lower()} "
    for i in range(len(t) - 1):
        v[int(hashlib.md5((model + t[i:i + 2]).encode()).hexdigest(), 16) % dim] += 1
    return v.tolist()

def _ollama(texts, model):
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    if not host.startswith("http"):
        host = "http://" + host
    def post(path, payload):
        req = urllib.request.Request(host + path, data=json.dumps(payload).encode(),
                                     headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read())
    try:
        try:
            return post("/api/embed", {"model": model, "input": texts})["embeddings"]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            body = e.read().decode(errors="replace")
            if "model" in body.lower():                      # 模型還沒下載
                raise RuntimeError(f"Ollama 找不到模型 {model}，請先執行：ollama pull {model}")
            # 舊版 Ollama 沒有 /api/embed，改用舊的 API 一筆一筆算
            return [post("/api/embeddings", {"model": model, "prompt": t})["embedding"] for t in texts]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Ollama 回應錯誤 {e.code}：{e.read().decode(errors='replace')[:200]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"連不上 Ollama（{host}）：{e.reason}。請確認 Ollama 有在執行（ollama serve）")

def embed(texts, model):
    """回傳正規化後的向量（每列一筆）。沒算過的才會去問 Ollama。"""
    if EMBEDDER == "fake":                                   # 假向量不寫進快取，免得混進真的結果
        m = np.array([_fake(t, model) for t in texts], dtype=float)
        return m / np.linalg.norm(m, axis=1, keepdims=True)
    cache = json.load(open(CACHE_PATH, encoding="utf-8")) if os.path.exists(CACHE_PATH) else {}
    missing = [t for t in dict.fromkeys(texts) if _key(t, model) not in cache]
    if missing:
        vectors = _ollama(missing, model)
        if len(vectors) != len(missing) or not np.isfinite(np.array(vectors, dtype=float)).all():
            raise RuntimeError(f"模型 {model} 回傳的向量數量不對或含有無效數值")
        cache = json.load(open(CACHE_PATH, encoding="utf-8")) if os.path.exists(CACHE_PATH) else {}
        for t, v in zip(missing, vectors):
            cache[_key(t, model)] = [round(float(x), 5) for x in v]
        tmp = f"{CACHE_PATH}.{os.getpid()}.tmp"
        json.dump(cache, open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, CACHE_PATH)                          # 原子性寫入，避免多個行程同時寫壞檔案
    m = np.array([cache[_key(t, model)] for t in texts], dtype=float)
    return m / np.linalg.norm(m, axis=1, keepdims=True)

_DOC_VECS = {}
def semantic_ranked(query, model):
    """回傳 [(doc_id, cosine 相似度)]，所有文件由高到低"""
    if model not in _DOC_VECS:
        _DOC_VECS[model] = embed([CORPUS[i] for i in IDS], model)
    sims = _DOC_VECS[model] @ embed([query], model)[0]
    return sorted(zip(IDS, (float(s) for s in sims)), key=lambda x: -x[1])

# ---------- 檢索器 ----------
def retrieve(query, mode, tokenizer=None, model=None, threshold=None):
    """回傳 (doc_id 或 "NONE", 細節)。規則和 P8 完全一樣。"""
    if mode == "bm25":
        bm = bm25_ranked(query, tokenizer)
        return (bm[0][0] if bm else "NONE"), {"bm25_top": bm[:1]}
    sem = semantic_ranked(query, model)
    top_id, top_sim = sem[0]
    if mode == "semantic":
        return (top_id if top_sim >= threshold else "NONE"), {"sim": round(top_sim, 3), "nearest": top_id}
    if mode == "hybrid":
        bm = bm25_ranked(query, tokenizer)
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

def load_settings():
    path = os.path.join(HERE, "threshold.json")
    if not os.path.exists(path):
        raise RuntimeError("找不到 threshold.json，請先執行 tune_threshold.py")
    t = json.load(open(path, encoding="utf-8"))
    if t.get("embedder") != EMBEDDER:
        raise RuntimeError(f"threshold.json 是用 {t.get('embedder')} 的向量調的，現在是 {EMBEDDER}，請重新執行 tune_threshold.py")
    return t

def call_api(prompt, options, context):
    cfg = options.get("config", {})
    mode = cfg.get("mode", "bm25")
    try:
        if mode == "bm25":
            doc, detail = retrieve(prompt, "bm25", tokenizer=cfg["tokenizer"])
            return {"output": doc, "metadata": detail}
        s = load_settings()
        if mode == "semantic":
            used = {"model": cfg["model"], "threshold": s["semantic"][cfg["model"]]["threshold"]}
        else:
            used = {k: s["hybrid"][k] for k in ("tokenizer", "model", "threshold")}
        doc, detail = retrieve(prompt, mode, **used)
        return {"output": doc, "metadata": {**detail, **used}}
    except Exception as e:
        return {"error": str(e)}
