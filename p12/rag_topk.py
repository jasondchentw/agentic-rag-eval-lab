"""P12：交給模型一份文件，還是三份？

P8b 和 P11b 都只把「最接近的一份文件」交給模型。P11b 有一題檢索排錯（正確文件排在第二），
模型拿不到正確文件，只能拒答。這裡只改一個變數：config.k = 1 或 3，其他都一樣。

知識庫、題目、向量都沿用 p11（繁體中文、bge-m3），向量讀自 p11/embeddings_cache.json，不需要 Ollama。
沒有相似度門檻，一律由模型決定要回答還是拒答。
為了知道模型到底是根據哪一份文件回答的，提示要求它在句尾標出文件編號，例如 [2]。
"""
import json, os, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p11"))
import retrievers as R  # noqa: E402

MODEL = "claude-haiku-5-5"
EMBED_MODEL = "bge-m3"
ABSTAIN = "根據現有文件，我無法回答這個問題。"
BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")

SYSTEM = f"""你是一家網路商店的客服助理。
只能根據下面的參考文件回答。
如果這些參考文件都沒有回答客人的問題，請只回覆下面這一句，一個字都不要改：
{ABSTAIN}
如果可以回答，請控制在一到兩句，並在句尾用方括號標出你根據的是第幾份文件，例如 [1]。

參考文件：
{{docs}}"""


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
        raise RuntimeError(f"模型沒有輸出任何文字（stop_reason={body.get('stop_reason')}，"
                           f"output_tokens={body['usage'].get('output_tokens')}）")
    return text, body["usage"]


def call_api(prompt, options, context):
    k = int(options.get("config", {}).get("k", 1))
    try:
        ranked = R.semantic_ranked(prompt, EMBED_MODEL)[:k]
        retrieved = [doc for doc, _ in ranked]
        docs = "\n".join(f"[{i}] {R.CORPUS[doc]}" for i, doc in enumerate(retrieved, 1))
        text, usage = call_claude(SYSTEM.format(docs=docs), prompt)
        return {"output": text,
                "metadata": {"k": k, "retrieved": retrieved, "sims": [round(s, 3) for _, s in ranked]},
                "tokenUsage": {"prompt": usage["input_tokens"], "completion": usage["output_tokens"],
                               "total": usage["input_tokens"] + usage["output_tokens"]}}
    except KeyError as e:
        return {"error": f"缺少設定：{e}（ANTHROPIC_API_KEY 有設定嗎？）"}
    except Exception as e:
        return {"error": str(e)}
