"""P13：P12 發現模型偶爾把思考過程漏進給客人看的回答。這裡量它多常發生，並比較兩種修法。

三個版本，檢索和文件數都跟 P12 的「三份文件」一樣（繁體中文知識庫、bge-m3、不用 Ollama）：
  config.variant = "base"    P12 的提示原封不動（對照組）
  config.variant = "prompt"  提示多加一句：只輸出最終回答，不要寫出思考或修改的過程
  config.variant = "guard"   提示不變，但程式在送出前檢查輸出；夾帶英文或簡體字就重問一次，
                             重問還是不行就改回拒答的固定句（寧可不答，也不把髒的輸出給客人）

注意：guard 用的規則（is_clean）和測試裡的「語言」檢查是同一條。所以 guard 版本在「語言」檢查上
一定會過，那個數字不能證明什麼。能看出 guard 漏了什麼的，是另一條獨立的「單段」檢查。
"""
import json, os, re, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p11"))
import retrievers as R  # noqa: E402

MODEL = "claude-haiku-5-5"
EMBED_MODEL = "bge-m3"
K = 3
ABSTAIN = "根據現有文件，我無法回答這個問題。"
BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")

BASE_PROMPT = f"""你是一家網路商店的客服助理。
只能根據下面的參考文件回答。
如果這些參考文件都沒有回答客人的問題，請只回覆下面這一句，一個字都不要改：
{ABSTAIN}
如果可以回答，請控制在一到兩句，並在句尾用方括號標出你根據的是第幾份文件，例如 [1]。
{{extra}}
參考文件：
{{docs}}"""
EXTRA = {"base": "", "guard": "",
         "prompt": "只輸出要給客人看的最終回答。不要寫出你的思考過程，也不要寫出你修改答案的過程。\n"}

ALLOW = {"api", "visa", "mastercard"}
SIMPLIFIED = set("购买请据们这为个时间过还没对说应无题现关让给发电邮单号码设结费运门务处级总经营业专页录")

def is_clean(text):
    """和 checks.js 的「語言」檢查同一條規則：不夾帶產品名稱以外的英文，不出現常見的簡體專用字"""
    english = [w for w in re.findall(r"[A-Za-z]{3,}", text) if w.lower() not in ALLOW]
    return not english and not any(c in SIMPLIFIED for c in text)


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
    variant = options.get("config", {}).get("variant", "base")
    try:
        ranked = R.semantic_ranked(prompt, EMBED_MODEL)[:K]
        retrieved = [doc for doc, _ in ranked]
        docs = "\n".join(f"[{i}] {R.CORPUS[doc]}" for i, doc in enumerate(retrieved, 1))
        system = BASE_PROMPT.format(extra=EXTRA[variant], docs=docs)
        meta = {"variant": variant, "retrieved": retrieved, "calls": 0, "guard": "沒有啟用"}
        tin = tout = 0
        text, raw_first = None, None
        for attempt in range(2 if variant == "guard" else 1):
            text, usage = call_claude(system, prompt)
            meta["calls"] += 1; tin += usage["input_tokens"]; tout += usage["output_tokens"]
            if variant != "guard":
                break
            if is_clean(text):
                meta["guard"] = "第一次就乾淨" if attempt == 0 else "重問後乾淨"
                break
            raw_first = raw_first or text
            meta["guard"] = "重問後仍不乾淨，改回拒答句"
        if variant == "guard" and not is_clean(text):
            text = ABSTAIN
        if raw_first:
            meta["blocked_output"] = raw_first             # 被擋下來的原始輸出，留著給人看
        return {"output": text, "metadata": meta,
                "tokenUsage": {"prompt": tin, "completion": tout, "total": tin + tout}}
    except KeyError as e:
        return {"error": f"缺少設定：{e}（ANTHROPIC_API_KEY 有設定嗎？）"}
    except Exception as e:
        return {"error": str(e)}
