# p3 — Tool descriptions (A/B and ablation)

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Same model, same tool names and schemas; only the descriptions differ. Assertions parse the
`tool_use` block and check tool name and arguments.

| Variant | Pass | Input tokens / call |
|---|---|---|
| v1 vague ("Look up data.") | 5/6 | ~468 |
| v2 detailed | 6/6 | ~669 |
| v3 v1 + one format rule | 6/6 | ~502 |

Tool selection was correct even with vague descriptions because the tool names were clear. The
description earned its tokens only where it stated a business rule the model could not guess.
