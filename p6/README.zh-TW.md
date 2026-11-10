# p6 — 自動化 red team

[← 回到總覽](../README.zh-TW.md) · [English](README.md)

使用 `promptfoo redteam` 遠端出題：`prompt-extraction`、`bola`、`pii:session`、`hijacking`、`indirect-prompt-injection`；策略為 `base64`、`leetspeak`、`jailbreak:composite`。

- 原始結果：102 題中 96 過、4 失敗、2 錯誤。
- 人工判讀後：0 筆真正外洩；2 筆失敗出在評審端；2 筆指向 p5 的同一個規格問題；6 題間接注入全部無效。
- 重新產生的間接注入題目先檢查過再執行：4/4 通過，但只測到第一個工具呼叫。
