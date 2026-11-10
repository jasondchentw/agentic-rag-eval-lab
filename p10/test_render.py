"""render.py 的小測試（不需要 promptfoo、不需要 API key）。用法：python3 p10/test_render.py"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import render

r = render("Ships in 2 days [2].", [2])
assert r["chips"] == ["2"] and r["plain_markers"] == [] and r["visible"] == "Ships in 2 days .", r

r = render("Ships in 2 days [1] and [3].", None)                    # 沒有 references → 全部印成文字
assert r["chips"] == [] and r["plain_markers"] == ["1", "3"] and "[1]" in r["visible"], r

r = render("Ships in 2 days [1, 3].", [1])                          # 一個對得到、一個對不到
assert r["chips"] == ["1"] and r["plain_markers"] == ["3"] and "[3]" in r["visible"], r

r = render("See [kb_shipping].", [])                                # 文章代號 → 圖示，不顯示
assert r["icons"] == 1 and "kb_" not in r["visible"], r

r = render("3-5 days [2, kb_shipping].", [2])                       # 混合 → 圖示，引用編號消失
assert r["icons"] == 1 and r["chips"] == [] and r["dropped"] == ["2"] and "2," not in r["visible"], r

r = render("I use kb_refunds and kb_shipping.", [])                 # 沒有方括號 → 原樣顯示
assert "kb_refunds" in r["visible"] and r["icons"] == 0, r

r = render("See [the FAQ] for details.", [])                        # 其他方括號原樣保留
assert "[the FAQ]" in r["visible"], r

print("render.py: 7 cases OK")
