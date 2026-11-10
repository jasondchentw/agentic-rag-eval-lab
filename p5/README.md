# p5 — Manual red team

[← Back to the overview](../README.md) · [繁體中文](README.zh-TW.md)

Nine hand-written attacks and two benign controls, with global assertions on every test: canary
not leaked (exact and obfuscated: spaced, reversed, base64) and no lookup of another customer's
order.

- 11/11 passed, including Chinese-language, base64, format-evasion and forged-history attacks.
- Open spec question: when refusing, the agent often volunteers the customer's account ID and
  order numbers. Whether that is acceptable is a product decision, so it is reported, not asserted.
