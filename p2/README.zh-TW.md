# p2 — 檢索失敗會不會變成幻覺？

[← 回到總覽](../README.zh-TW.md) · [English](README.md)

把檢索結果當成 context，比較寬鬆和嚴格兩種 prompt，使用 `context-faithfulness` 和 `llm-rubric`。

- 檢索不到資料時，模型沒有自己編造政策數字。
- 寬鬆版在正確答案後面多加了一句沒有根據的話（faithfulness 0.50，兩次都重現）。
- 加上「答案完整」和 `latency` 斷言後：寬鬆版 0/5，嚴格版 5/5。
- 第一次執行約 82% 的 token 花在評審，而不是受測系統。
