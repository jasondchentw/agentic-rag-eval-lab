"""P11b：把 P8b 搬到中文。檢索之後接上生成，比較兩種「決定要不要回答」的做法。
  config.gate = "threshold"  相似度低於門檻就直接放棄，不問模型（P11 的做法）
  config.gate = "model"      一律把最接近的文件交給模型，由模型判斷能不能回答

檢索用 P11 的語意搜尋（多語言模型 bge-m3），向量讀自 embeddings_cache.json，所以不需要 Ollama。
門檻讀自 threshold.json，就是 P11 用開發題選出來的那一個，這裡沒有重新調。
生成用 Claude，只用 Python 標準函式庫呼叫 API。系統提示和「放棄」的句子都改成中文。
"""
import json, os, urllib.error, urllib.request

import retrievers as R

MODEL = "claude-haiku-5-5"
EMBED_MODEL = "bge-m3"
ABSTAIN = "根據現有文件，我無法回答這個問題。"
BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")

SYSTEM = f"""你是一家網路商店的客服助理。
只能根據下面的參考文件回答。
如果參考文件沒有回答客人的問題，請只回覆下面這一句，一個字都不要改：
{ABSTAIN}
回答請控制在一到兩句。

參考文件：
{{doc}}"""


def call_claude(system, question):
    req = urllib.request.Request(
        BASE_URL + "/v1/messages",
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
        doc_id, sim = R.semantic_ranked(prompt, EMBED_MODEL)[0]
        meta = {"gate": gate, "nearest": doc_id, "sim": round(sim, 3), "llm_called": False}
        if gate == "threshold":
            threshold = R.load_settings()["semantic"][EMBED_MODEL]["threshold"]
            meta["threshold"] = threshold
            if sim < threshold:
                return {"output": f"{ABSTAIN}（相似度 {sim:.2f} 低於門檻 {threshold}）", "metadata": meta}
        text, usage = call_claude(SYSTEM.format(doc=R.CORPUS[doc_id]), prompt)
        meta["llm_called"] = True
        return {"output": text, "metadata": meta,
                "tokenUsage": {"prompt": usage["input_tokens"], "completion": usage["output_tokens"],
                               "total": usage["input_tokens"] + usage["output_tokens"]}}
    except KeyError as e:
        return {"error": f"缺少設定：{e}（ANTHROPIC_API_KEY 有設定嗎？）"}
    except Exception as e:
        return {"error": str(e)}
