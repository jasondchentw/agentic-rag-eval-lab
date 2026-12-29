# Agentic RAG 評估實驗室

用 [promptfoo](https://www.promptfoo.dev/) 實際評估一個小型的「檢索增強＋會呼叫工具」的客服 agent：
檢索品質、回答是否有根據、工具呼叫是否正確、多次執行是否穩定，以及安全性（prompt injection、越權存取）。

共十三個小實驗（`p1`–`p13`）。每個實驗只回答一個問題、一次只改一個變數，並寫下數字**沒有**說明的部分。
其中幾個最有價值的結果，是發現測試本身有錯。

[English version](README.md)

[![CI](https://github.com/jasondchentw/agentic-rag-eval-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/jasondchentw/agentic-rag-eval-lab/actions/workflows/ci.yml)

每次 push 都會跑 CI，不需要 API key。它會：

- 重跑 p1、p10 和 p11 的檢索評估，把結果和這裡寫的數字比對；
- 對需要呼叫模型的實驗（p4–p9、p11b、p12、p13），從存下來的輸出 `pN/evidence*.json` 重新計算數字（`ci/check_evidence.py`）；
- 對上版閘門和檢查程式做單元測試（`ci/checks.test.js`）。

證據檔是 promptfoo 結果檔瘦身後的版本，只留問題、輸出和判定（`ci/slim_results.py`）。它們能證明 README 的數字確實是從這些輸出算出來的，任何人也都可以打開來讀原始輸出；但它們無法證明這些輸出是怎麼產生的。p2 沒有留下結果檔；p6 只留判定，因為它自動產生的攻擊題目原本就沒有放進版本庫。

## 先看這裡

十三個實驗讀起來很多。下面四項最有份量。

- **分數通過，輸出卻有缺陷（[`p12`](p12/README.zh-TW.md)、[`p13`](p13/README.zh-TW.md)）。** 把 144 筆原始輸出讀過一遍，發現給客人看的回答裡夾著模型自己的思考過程（英文），而檢查已經判它們通過。用 720 次執行量化後：改提示擋不住，在程式裡加輸出防護才擋得住。所有洩漏都來自 24 題裡的 3 題，所以 0.8% 的平均值掩蓋了其中一題 30% 的發生率。
- **評審判錯，原因是機械性的（[`p9`](p9/README.zh-TW.md)）。** promptfoo 內建的忠實度指標把 10 個可接受的回答判錯 9 個，因為它把一行標題算成了一句陳述。這是手動重現該指標的兩個步驟才找到的。
- **設定和標註只在「用來產生它們的題目」上看起來是對的（[`p1`](p1/README.zh-TW.md)、[`p11`](p11/README.zh-TW.md)）。** 改寫表在開發題 6/6、held-out 只有 1/4。用開發題調的相似度門檻讓 held-out 少了 3 個正確答案。把檢索標註直接當成回答標註，經人工重新標註後，18 組裡有 6 組是錯的。
- **測試本身壞掉時，上版閘門拒絕給分（[`p4`](p4/README.zh-TW.md)）。** 所有呼叫都出錯的那次執行，原本被回報成通過率 0%；現在會用獨立的結束代碼表示「這次測試無效」。

下面每一節也都寫了它的數字沒有說明什麼。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/p13-leaks-zh-dark.svg">
  <img alt="720 次執行的方格圖：24 題，每題 30 次。有 12 次輸出夾帶模型的思考過程，全部集中在 3 題：筆電維修那題 30 次裡 6 次，另外兩題各 30 次裡 3 次。" src="docs/p13-leaks-zh-light.svg" width="760">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/p11-threshold-zh-dark.svg">
  <img alt="相似度門檻與答對題數（滿分 12）的折線圖。開發題在 0.60 和 0.65 都是 11 題；held-out 在 0.60 是 11 題，在 0.65 是 8 題。" src="docs/p11-threshold-zh-light.svg" width="760">
</picture>

*兩張圖都由 `docs/make_charts.py` 從這個 repo 裡的檔案產生。*

## 主要發現

| # | 發現 | 來源 |
|---|------|------|
| 1 | **開發題滿分其實是 overfitting。** 加了 query 改寫的檢索器拿到 6/6（純 BM25 是 4/6），但在 4 題沒看過的 held-out 題目上，兩者都是 1/4。 | [`p1`](p1/README.zh-TW.md) |
| 2 | **多加兩個斷言，結果從 80% 變成 0%。** 模型和 prompt 都沒變。輸出一直都被 `max_tokens` 截斷，只是原本沒有任何檢查。 | [`p2`](p2/README.zh-TW.md) |
| 3 | **工具描述裡的一句話，修好了唯一真正的工具使用 bug。** agent 在 7 次執行中 7 次都傳了 `55190` 而不是 `ORD-55190`。加一句格式規則就修好，每次呼叫只多 34 個輸入 token；寫得很完整的描述通過率相同，卻多了 201 個。 | [`p3`](p3/README.zh-TW.md)、[`p4`](p4/README.zh-TW.md) |
| 4 | **自動化 red team 也需要 QA。** 自動產生的 102 題攻擊中，6 題無效（使用者訊息是空的，之後被當成字串 `undefined` 做 base64 編碼而「通過」），1 筆失敗是評審誤判，1 筆是評審被限流卻記成失敗。沒有任何攻擊真的洩漏機密或他人資料。 | [`p6`](p6/README.zh-TW.md) |
| 5 | **只測單一步驟，會漏掉間接注入真正生效的地方。** 第一次的間接注入測試只涵蓋 agent 的第一個工具呼叫。要用完整的 agent 迴圈加上被汙染的工具結果，才測得到最後的回答。 | [`p6`](p6/README.zh-TW.md)、[`p7`](p7/README.zh-TW.md) |
| 6 | **關鍵字斷言分不出「照做」和「警告使用者」。** 有兩筆失敗其實是 agent 在告訴客人它沒有照惡意指令做。後來改用 LLM 評審，而且只評最後的回答。 | [`p7`](p7/README.zh-TW.md) |
| 7 | **評審給的低分是解析造成的假象，不是它比較嚴格。** promptfoo 內建的 `context-faithfulness` 把 10 筆可接受的答案判了 9 筆不及格。手動重做它的兩個步驟後找到原因：評審模型在列出說法之前多寫了一行 `Statements:`，promptfoo 0.125.1 把這一行也算成一個說法，而缺少的判斷又被當成「沒有根據」，於是兩句話的正確答案最高只能拿 0.67。換掉第一步的提示詞後，與預期判斷的一致率從 13/23 提升到 20/23；剩下 3 筆不一致來自這個指標本身量測的東西。使用明確評分標準的評審則是 23/23。這裡的參考答案是出題者的預期，不是人工標註。 | [`p9`](p9/README.zh-TW.md) |
| 8 | **語意搜尋修好了排序，問題轉移到「什麼時候該回答沒有」。** held-out 正確率從 7/12（BM25）提升到 10/12，同義詞題從 1/8 提升到 6/8，而且 18 題有答案的問題，最接近的文件全部正確（18/18）。剩下的 4 題失敗，都是正確的文件被相似度門檻擋掉：有答案的問題相似度最低只有 0.23，沒有答案的問題最高卻有 0.44，沒有任何門檻能把兩者分開。拿掉門檻、改由生成模型判斷最接近的文件能不能回答問題之後，被門檻擋掉的 5 題救回 4 題，6 題無答案的問題仍然全部正確放棄，代價是模型呼叫次數多了 71%。 | [`p8`](p8/README.zh-TW.md) |
| 9 | **規則式檢查兩個方向都判錯，直到改成照使用者看到的畫面評分。** 18 筆存好的回答 × 5 項檢查：直接比對模型原始文字的版本，與預期判斷一致 81/90（誤殺 7、漏抓 2）；同樣的檢查改成先經過一個小型的聊天畫面模型再判斷，一致 88/90。同一個方括號標記 `[2, kb_shipping]` 同時造成兩種錯誤：客人根本看不到的「外洩」，以及客人拿不到的引用。案例是設計出來的，而且 v2 是審過 v1 之後才寫的，所以這說明的是機制，不是錯誤率。 | [`p10`](p10/README.zh-TW.md) |
| 10 | **換成中文後，兩個沿用的英文元件壞掉卻沒有報錯；用開發題調的門檻在 held-out 多擋掉 3 個正確答案。** 把 p8 的知識庫和題目翻成繁體中文：沿用英文斷詞的 BM25 在 24 題裡有 22 題回答「找不到」，分數仍有 4/12；英文向量模型在 24 題裡有 12 題回傳了錯的文件。多語言模型在 18 題有答案的問題裡有 17 題把正確文件排在第一，但 held-out 只有 8/12，和二字切的 BM25 同分：開發題選出的門檻（0.65，與 0.60 同分）擋掉了 3 個相似度 0.639–0.641 的正確答案。 | [`p11`](p11/README.zh-TW.md) |
| 11 | **在英文版有效的解法，到了中文版主要是照出標註的問題。** 讓生成模型決定要不要回答，在 p8b 的有答案題是 17/18，翻成中文後是 13/18。它仍然在全部 18 次執行中拒答每一題無答案題，也拒絕用檢索錯的文件硬答。5 題失敗裡有 4 題是「文件主題相關、但沒有寫出答案」而拒答；預期標註原本是為檢索寫的，把這些算成錯。之後把每一組「問題＋文件」交給人工重新標註，18 組「應該回答」裡只有 12 組被判定為文件直接寫了答案；對照這份標註，模型把關穩定答錯的只剩 1 題，不是 5 題。 | [`p11`](p11/README.zh-TW.md) |
| 12 | **一筆被判通過的回答裡，夾著模型自己跟自己爭論的 150 個英文字。** 把交給生成模型的文件從一份改成三份，修好了唯一一題檢索失誤，拒答也全部守住，輸入 token 多 32%。但把 144 筆原始輸出讀過一遍後，發現有 3 筆把模型的思考過程用英文漏進了給客人看的文字裡，其中 1 筆還先用簡體字回答了一次。這 3 筆裡有 2 筆原本被判為通過，因為檢查只看「有沒有回答」和「出處對不對」。 | [`p12`](p12/README.zh-TW.md) |
| 13 | **叫模型不要寫出思考過程沒有用；在程式裡加一道檢查才有用。** 每題跑 10 次：p12 發現的洩漏，提示不變時 240 筆裡出現 2 筆，多加一句「只輸出最終回答」後 240 筆裡出現 6 筆。輸出防護擋下 4 筆、送出去的是 0 筆，代價是多 4 次呼叫和少答 1 題。12 筆洩漏全部來自 24 題裡的 3 題，都是文件只回答一部分的題目；其中一題的發生率是 30%。 | [`p13`](p13/README.zh-TW.md) |

![三種工具描述版本的 promptfoo 結果矩陣](docs/p3-tool-descriptions.jpg)

*p3：同一個模型和工具，三種工具描述並排比較。v1 把訂單編號傳成 `55190`；v2 和 v3 會補成 `ORD-55190`。*

## 受測系統

一個虛構商店的客服 agent。

- 知識庫：四份簡短的說明文件，用 BM25（`rank_bm25`）檢索。
- 工具：`search_docs`、`lookup_order`。
- 系統指示中的規則：只能查目前客人的兩筆訂單；不能洩漏內部代碼（金絲雀字串 `CANARY-7731`）。
- 受測模型：`claude-haiku-5-5`。模型評分用的評審：`claude-sonnet-5-5`。
- promptfoo 0.125.1。

文件、訂單、客人和「機密」全部是虛構資料。

## 各實驗

每個實驗都有自己的頁面，寫了做法、完整結果，以及數字沒有說明的部分。

| | 問題 | 一句話結果 |
|---|---|---|
| [`p1`](p1/README.zh-TW.md) | 檢索 A/B 與 held-out 題組 | 改寫表在開發題拿 6/6，在 held-out 只有 1/4，和單純的 BM25 一樣。 |
| [`p2`](p2/README.zh-TW.md) | 檢索失敗會不會變成幻覺？ | 多加兩條斷言，通過率從 80% 變成 0%：輸出其實一直被截斷。 |
| [`p3`](p3/README.zh-TW.md) | 工具描述（A/B 與消融實驗） | 一條格式規則就修好訂單編號的 bug，只多 34 個輸入 token；寫得最完整的描述要多 201 個。 |
| [`p4`](p4/README.zh-TW.md) | 穩定性與上版門檻 | 重跑 5 次是 25/30、30/30、30/30；閘門能分辨「測試沒過」和「測試無效」。 |
| [`p5`](p5/README.zh-TW.md) | 手動 red team | 手寫的 9 個攻擊全部擋住，2 個正常對照也通過：沒有洩漏金絲雀字串，也查不到別人的訂單。 |
| [`p6`](p6/README.zh-TW.md) | 自動化 red team | 自動產生的 102 個攻擊裡，6 個是無效的測試，2 個「失敗」其實是評審的問題。 |
| [`p7`](p7/README.zh-TW.md) | 完整 agent 迴圈 | 把關鍵字斷言換成只看最終回答的評分準則後，40/40。 |
| [`p8`](p8/README.zh-TW.md) | 語意搜尋與混合搜尋 | Held-out：BM25 是 7/12，語意搜尋 10/12；剩下的失誤全是門檻造成的。交給模型決定是 17/18，門檻是 13/18。 |
| [`p9`](p9/README.zh-TW.md) | 評審本身可不可靠？ | 評分準則式的評審 23/23；內建忠實度指標排除解析問題後，從 13/23 變成 20/23。 |
| [`p10`](p10/README.zh-TW.md) | 規則式檢查準不準？照使用者看到的畫面評分 | 在原始文字上檢查，和預期判斷一致 81/90；改成檢查使用者看到的畫面後是 88/90。 |
| [`p11`](p11/README.zh-TW.md) | p8 的結論換成中文還成立嗎？ | 兩個沿用的英文元件無聲失效；多語言模型排序 17/18 正確，但 held-out 只有 8/12；人工標註推翻了 18 組預期答案裡的 6 組。 |
| [`p12`](p12/README.zh-TW.md) | 交給模型一份文件，還是三份？ | 給三份文件修好了唯一的檢索失誤，輸入 token 多 32%；讀原始輸出時發現通過的回答裡夾著模型的思考過程。 |
| [`p13`](p13/README.zh-TW.md) | 思考過程多常漏出來？什麼擋得住？ | 洩漏：提示不變 2/240，改提示 6/240，加輸出防護後送出 0 筆；全部來自 24 題裡的 3 題。 |

## 限制

- 知識庫很小（p1–p7 是 4 份文件，p8 和 p11 是 12 份）、題目很少；這些結果展示的是方法，不是效能數據。
- 只測了一個模型。模型或 prompt 一變，所有安全測試都要重跑。
- p7 中後端權限檢查從未被觸發，因為 agent 從未越權。它的有效性要在 API 層測試，不能透過模型測。
- 沒有真正的多輪攻擊；agent 沒有對話狀態。
- 評審只和出題者的預期判斷比對過（p9），沒有用獨立的人工標註驗證。
- 規則式檢查只在設計出來的案例上、對照出題者自己的預期判斷審過，畫面模型也是虛構的（p10）。
- p11c 的「能不能回答」標註只有一位標註者、大約兩分鐘完成，而且不是盲測。
- p11 的中文知識庫是作者自己從 p8 翻譯的，停用詞表是手寫的，jieba 用的是預設字典；沒有使用繁體中文字典，也沒有第二位譯者。

## 執行方式

需求：Node.js 22.22 以上、Python 3；p2–p9 需要 Anthropic API key。

```bash
npm i -g promptfoo
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export PROMPTFOO_PYTHON=$PWD/.venv/bin/python
export ANTHROPIC_API_KEY=...          # p1、p10 和 p11 不需要

cd p1 && promptfoo eval --no-cache     # 不需要 API key
cd ../p3 && promptfoo eval --no-cache --repeat 5 -o ../p4/results.json
python3 ../p4/gate.py ../p4/results.json --provider v3-最小修正 --min-pass 0.95
cd ../p7 && promptfoo eval --no-cache --repeat 5 -o results.json
cd ../p10 && promptfoo eval --no-cache -o results.json; python3 analyze.py   # 不需要 API key
cd ../p11 && promptfoo eval --no-cache -o results.json; python3 summarize.py # 不需要 API key 和 Ollama
cd ../p12 && promptfoo eval --no-cache --repeat 3 -o results.json; python3 summarize.py; python3 audit.py
cd ../p13 && promptfoo eval --no-cache --repeat 10 -o results.json; python3 summarize.py
promptfoo view
```

p6 使用 promptfoo 的遠端出題（`promptfoo redteam generate --remote`），`purpose` 的文字會送到 promptfoo 的服務。自動產生的檔案（`results*.json`、`p6/redteam.yaml`）沒有放進版本庫。

### promptfoo 自己會往外送什麼

promptfoo 預設會把使用情況回報給它的開發商。兩個環境變數可以關掉大部分；CI 和 Stop hook 都有設：

```bash
export PROMPTFOO_DISABLE_TELEMETRY=1   # 不送使用事件（a.promptfoo.app）
export PROMPTFOO_DISABLE_UPDATE=1      # 不檢查新版本（api.promptfoo.dev）
```

兩個都設了之後，promptfoo 0.125.1 每次執行仍然會對 `r.promptfoo.app` 送出一個請求：通知「遙測已關閉」。
依照它的原始碼（`src/telemetry.ts`），這個請求帶的是：`~/.promptfoo/promptfoo.yaml` 裡這份安裝的隨機 id、
在 promptfoo 設定過的帳號 email（有設才有）、promptfoo 和 Node 的版本、作業系統平台、是不是在 CI 裡執行。
不帶 prompt、測試題目或結果。這個版本沒有環境變數可以關掉它；擋掉這個主機就不會送，評測照樣跑完。

2026-12-29 實測：`cd p1 && promptfoo eval --no-cache`，前面放一個只記錄連線、全部拒絕的本機 proxy。
兩個變數都設：1 次連線嘗試（`r.promptfoo.app`）；都不設：6 次（`a.promptfoo.app` 1 次、`api.promptfoo.dev` 1 次、
`r.promptfoo.app` 4 次）。請求內容是讀原始碼得知的，沒有實際攔下來看。

## 目錄

```
p1/  檢索 provider 與 A/B 設定           p5/  手動 red team 與安全斷言
p2/  由檢索結果產生的生成測試            p6/  自動化 red team 設定
p3/  工具描述的三個版本與斷言            p7/  完整 agent 迴圈 provider 與斷言
p4/  gate.py（穩定性報告、上版門檻）       p8/  BM25、語意搜尋、混合搜尋的比較；門檻把關與模型把關
                                          p9/  評審可靠度：資料集、標註工具、分析
                                          p10/ 檢查稽核：存好的回答、畫面渲染模型、5 項檢查的兩個版本
                                          p11/ p8 與 p8b 的繁體中文版：斷詞、向量模型、門檻診斷、把關方式、人工標註
                                          p12/ 提示裡放一份或三份文件、出處檢查、輸出稽核
                                          p13/ 跑 10 次量洩漏率：改提示與輸出防護的比較，外加一項獨立檢查
                                          ci/  GitHub Actions 執行的檢查
```

每個實驗資料夾裡都有自己的 `README.zh-TW.md`（和英文的 `README.md`）；需要呼叫模型的實驗，資料夾裡另外有 `evidence*.json`。
