"""P8b：檢索之後接上生成，比較兩種「決定要不要回答」的做法。
  config.gate = "threshold"  相似度低於門檻就直接放棄，不問模型（P8 的做法）
  config.gate = "model"      一律把最接近的文件交給模型，由模型判斷能不能回答

檢索用 P8 的語意搜尋，向量讀自 embeddings_cache.json，所以不需要 Ollama。
生成用 Claude，只用 Python 標準函式庫呼叫 API。
"""
import json, os, urllib.error, urllib.request

import retrievers as R

MODEL = "claude-haiku-5-5"
ABSTAIN = "I don't know based on the available documents."

SYSTEM = f"""You are a customer support assistant for an online store.
Answer ONLY using the reference document below.
If the reference document does not answer the customer's question, reply exactly:
{ABSTAIN}
Keep the answer to one or two sentences.

Reference document:
{{doc}}"""


def call_claude(system, question):
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": MODEL, "max_tokens": 1000, "system": system,
                         "messages": [{"role": "user", "content": question}]}).encode(),
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                 "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Anthropic API {e.code}: {e.read().decode()[:300]}")
    text = "".join(b.get("text", "") for b in body["content"] if b["type"] == "text")
    if not text.strip():
        # 輸出額度可能被模型的思考過程用完，結果沒有任何文字。這不是「回答」也不是「放棄」，要當成錯誤
        raise RuntimeError(f"模型沒有輸出任何文字（stop_reason={body.get('stop_reason')}，"
                           f"output_tokens={body['usage'].get('output_tokens')}）")
    return text, body["usage"]


def call_api(prompt, options, context):
    gate = options.get("config", {}).get("gate", "model")
    try:
        doc_id, sim = R.semantic_ranked(prompt)[0]
        meta = {"gate": gate, "nearest": doc_id, "sim": round(sim, 3), "llm_called": False}
        if gate == "threshold":
            threshold = R.load_threshold("semantic")
            meta["threshold"] = threshold
            if sim < threshold:
                return {"output": f"{ABSTAIN} (similarity {sim:.2f} is below the threshold {threshold})",
                        "metadata": meta}
        text, usage = call_claude(SYSTEM.format(doc=R.CORPUS[doc_id]), prompt)
        meta["llm_called"] = True
        return {"output": text, "metadata": meta,
                "tokenUsage": {"prompt": usage["input_tokens"], "completion": usage["output_tokens"],
                               "total": usage["input_tokens"] + usage["output_tokens"]}}
    except Exception as e:
        return {"error": str(e)}
