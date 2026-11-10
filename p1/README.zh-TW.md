# p1 — 檢索 A/B 與 held-out 題組

[← 回到總覽](../README.zh-TW.md) · [English](README.md)

兩個檢索器包成 Python provider，用決定性的 `equals` 斷言。

| 題組 | v1 BM25 | v2 改寫＋BM25 |
|---|---|---|
| 開發題（6） | 4/6 | 6/6 |
| Held-out（4） | 1/4 | 1/4 |

v2 的改寫表是看著開發題寫的。真正的缺陷（字面比對找不到同義詞）沒有被解決，留到 p8 處理。
