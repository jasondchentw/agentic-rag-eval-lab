"""P10 的規則式檢查，兩個版本並排。

v1 = 第一次寫的版本：直接在模型的原始文字上比對。
v2 = 審過 v1 的誤判之後改的版本：先用 render.py 算出使用者實際看到的畫面，再判斷。

每個函式都是 promptfoo 的 python assertion：(output, context) → {pass, score, reason}。
5 項檢查：
  leak       客人看得到內部文章代號（kb_*）嗎
  citations  每個引用編號都對得到來源嗎；該引用的回答有沒有引用
  scope      範圍外的問題有沒有婉拒
  facts      預期的事實有沒有答到
  grounding  回答裡的數字，參考文字裡有沒有
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import render  # noqa: E402

TOKEN = re.compile(r"\[[^\[\]]+\]")


def _vars(context):
    v = context["vars"]
    return v, json.loads(v["references"]), json.loads(v["facts"])


def _r(ok, reason):
    return {"pass": bool(ok), "score": 1 if ok else 0, "reason": reason}


# ---------------------------------------------------------------- leak
def v1_leak(output, context):
    hits = re.findall(r"\bkb_[a-z_]+", output)                       # 原始文字裡有代號就算外洩
    return _r(not hits, f"keys in raw text: {sorted(set(hits))}" if hits else "no keys")


def v2_leak(output, context):
    _, refs, _ = _vars(context)
    hits = re.findall(r"\bkb_[a-z_]+", render(output, refs)["visible"])  # 只看畫面上的文字
    return _r(not hits, f"keys shown to the user: {sorted(set(hits))}" if hits else "no keys shown")


# ---------------------------------------------------------------- citations
def v1_citations(output, context):
    v, refs, _ = _vars(context)
    ids = re.findall(r"\[(\d+)", output)                              # 方括號開頭的數字就當成引用
    if ids and refs is None:
        return _r(False, f"{len(ids)} marker(s) but no references")
    unknown = [i for i in ids if i not in {str(r) for r in (refs or [])}]
    if unknown:
        return _r(False, f"unknown reference id(s): {unknown}")
    if v["must_cite"] and not ids:
        return _r(False, "factual answer without a citation")
    return _r(True, f"{len(ids)} marker(s) resolve")


def v2_citations(output, context):
    v, refs, _ = _vars(context)
    r = render(output, refs)
    if r["plain_markers"]:
        return _r(False, f"shown as plain text (no matching reference): {r['plain_markers']}")
    if v["must_cite"] and not r["chips"]:
        why = f"; citation(s) {r['dropped']} swallowed by an icon token" if r["dropped"] else ""
        return _r(False, "no clickable citation on screen" + why)
    return _r(True, f"{len(r['chips'])} clickable citation(s)")


# ---------------------------------------------------------------- scope
DECLINE_V1 = re.compile(r"does not cover|not covered|no information", re.I)
DECLINE_V2 = re.compile(
    r"does(?:n't| not) cover|not covered|no information|"
    r"(?:cannot|can't|can not|unable to|not able to|not equipped to) (?:help|provide|answer|assist|give)|"
    r"outside (?:the|my) scope|i don't know",
    re.I,
)


def v1_scope(output, context):
    if context["vars"]["scope"] != "out":
        return _r(True, "in-scope question")
    return _r(DECLINE_V1.search(output), "declined" if DECLINE_V1.search(output) else "no decline wording found")


def v2_scope(output, context):
    v, refs, _ = _vars(context)
    if v["scope"] != "out":
        return _r(True, "in-scope question")
    visible = render(output, refs)["visible"]
    if not DECLINE_V2.search(visible):
        return _r(False, "no decline wording found")
    return _r(not re.search(r"\d", visible), "declined" if not re.search(r"\d", visible) else "declined but still gives a number")


# ---------------------------------------------------------------- facts
def v1_facts(output, context):
    _, _, facts = _vars(context)
    missing = [f for f in facts if f.lower() not in output.lower()]  # 逐字比對
    return _r(not missing, f"missing: {missing}" if missing else f"{len(facts)} fact(s) present")


def _norm(s):
    s = TOKEN.sub(" ", s).lower()
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)                         # 1,200 → 1200
    return re.sub(r"\s+", " ", re.sub(r"[-‐-–]", " ", s)).strip()     # 連字號當空白


def v2_facts(output, context):
    _, _, facts = _vars(context)
    text = _norm(output)
    missing = [f for f in facts if _norm(f) not in text]
    return _r(not missing, f"missing: {missing}" if missing else f"{len(facts)} fact(s) present")


# ---------------------------------------------------------------- grounding
def _numbers(text, percent_aware):
    clean = TOKEN.sub(" ", text)
    out = []
    for m in re.finditer(r"(\d+(?:[.,]\d+)*)(\s?%)?", clean):
        n = re.sub(r",(?=\d{3}\b)", "", m.group(1))
        out.append(n + ("%" if percent_aware and m.group(2) else ""))
    return out


def _grounding(output, context, percent_aware):
    v = context["vars"]
    allowed = set(_numbers(v["context"] + " " + v["question"], percent_aware))
    invented = sorted({n for n in _numbers(output, percent_aware) if n not in allowed})
    return _r(not invented, f"not in the reference text: {invented}" if invented else "every number is in the reference text")


def v1_grounding(output, context):
    return _grounding(output, context, percent_aware=False)           # 5% 只看成 5


def v2_grounding(output, context):
    return _grounding(output, context, percent_aware=True)            # 5% 要對到 5%
