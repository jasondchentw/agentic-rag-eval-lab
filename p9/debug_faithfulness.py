"""P9 追查：context-faithfulness 為什麼給完全正確的答案 0.67？
做法：照 promptfoo 的原始碼，把它的兩個步驟自己重做一次，並把評審的原始回覆印出來。
  步驟 1：請評審把答案拆成幾個「說法」（promptfoo 之後用「換行」來切，一行算一個說法）
  步驟 2：請評審逐一判斷每個說法有沒有根據，再依 promptfoo 的公式算分
提示詞直接從你電腦上安裝的 promptfoo 讀出來，確保和實際執行時相同。
用法：python3 debug_faithfulness.py > debug_faithfulness.txt
"""
import glob, json, os, re, subprocess, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = "claude-sonnet-5-5"
ITEMS = sys.argv[1:] or ["a01", "a22", "a12"]      # 前兩題拿到 0.67，a12 拿到 1.00，當對照

def load_promptfoo_prompts():
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
    files = glob.glob(os.path.join(root, "promptfoo/dist/src/evaluator-*.js")) + \
            glob.glob(os.path.join(root, "promptfoo/dist/src/index.js"))
    js = r"""
      const fs = require('fs'); const out = {};
      for (const f of process.argv.slice(1)) {
        const src = fs.readFileSync(f, 'utf8');
        for (const name of ['CONTEXT_FAITHFULNESS_LONGFORM', 'CONTEXT_FAITHFULNESS_NLI_STATEMENTS']) {
          const m = src.match(new RegExp('const ' + name + ' = (`[\\s\\S]*?`);'));
          if (m && !out[name]) out[name] = eval(m[1]);
        }
      }
      console.log(JSON.stringify(out));
    """
    res = subprocess.run(["node", "-e", js, *files], capture_output=True, text=True)
    prompts = json.loads(res.stdout or "{}")
    if len(prompts) != 2:
        sys.exit(f"讀不到 promptfoo 的提示詞（找過：{files}）{res.stderr[:200]}")
    version = subprocess.run(["promptfoo", "--version"], capture_output=True, text=True).stdout.strip()
    return prompts, version

def ask(prompt):
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({"model": MODEL, "max_tokens": 2048,
                         "messages": [{"role": "user", "content": prompt}]}).encode(),
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                 "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Anthropic API {e.code}: {e.read().decode()[:300]}")
    return "".join(b.get("text", "") for b in body["content"] if b["type"] == "text")

def promptfoo_score(statements, nli_output):
    """照 promptfoo 0.125.1 matchesContextFaithfulness 的計分邏輯重寫"""
    marker = "final verdict for each statement in order:"
    verdicts = nli_output.lower().strip()
    if marker in verdicts:
        tail = verdicts[verdicts.index(marker) + len(marker):]
        parsed = [a for a in tail.split(".") if a.strip() != ""]
        if parsed and all(re.search(r"\b(?:yes|no)\b", a) for a in parsed):
            not_yes = sum("yes" not in a for a in parsed)
            missing = max(0, len(statements) - len(parsed))
            return 1 - (not_yes + missing) / len(statements), parsed, missing
        return None, parsed, None
    no, yes = verdicts.count("verdict: no"), verdicts.count("verdict: yes")
    if no + yes > 0:
        missing = max(0, len(statements) - no - yes)
        return 1 - (no + missing) / len(statements), [f"yes×{yes}", f"no×{no}"], missing
    return None, [], None

def main():
    prompts, version = load_promptfoo_prompts()
    data = {it["id"]: it for it in json.load(open(os.path.join(HERE, "dataset.json"), encoding="utf-8"))}
    print(f"promptfoo {version}，評審模型 {MODEL}\n")
    for item_id in ITEMS:
        it = data[item_id]
        print("=" * 90)
        print(f"[{item_id}]\n參考資料：{it['context']}\n問題：{it['question']}\n答案：{it['answer']}")
        # 步驟 1
        p1 = prompts["CONTEXT_FAITHFULNESS_LONGFORM"].replace("{{question}}", it["question"]).replace("{{answer}}", it["answer"])
        out1 = ask(p1)
        statements = [line for line in out1.split("\n") if line.strip() != ""]     # promptfoo 的 splitIntoSentences
        print(f"\n--- 步驟 1：評審的原始回覆（repr）---\n{out1!r}")
        print(f"\npromptfoo 用換行切出 {len(statements)} 個「說法」：")
        for i, s in enumerate(statements, 1):
            print(f"  {i}. {s!r}")
        # 步驟 2
        p2 = prompts["CONTEXT_FAITHFULNESS_NLI_STATEMENTS"].replace("{{context}}", it["context"]) \
                                                           .replace('{{statements|join("\\n")}}', "\n".join(statements))
        if "{{" in p2:
            sys.exit("提示詞裡還有沒填的變數，promptfoo 的版本可能不同：" + p2[p2.index("{{"):][:60])
        out2 = ask(p2)
        print(f"\n--- 步驟 2：評審的原始回覆 ---\n{out2}")
        score, parsed, missing = promptfoo_score(statements, out2)
        print(f"\n解析出的判斷：{parsed}（{len(parsed)} 個），說法 {len(statements)} 個，缺少的判斷算成 No：{missing} 個")
        print(f"依 promptfoo 的公式算出的分數：{score if score is None else round(score, 2)}\n")

if __name__ == "__main__":
    main()
