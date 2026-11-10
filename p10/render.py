"""P10：把模型的原始回答，轉成「使用者在畫面上實際看到的東西」。

這是一個很小的前端渲染模型（合成的，不是任何真實產品的程式）：
  [1]、[1, 2]       全是數字 → 編號在 references 裡 → 可點的引用 chip；不在 → 原樣印成文字
  [kb_shipping]     有一項是文章代號（kb_*）→ 畫成「相關文章」圖示，代號不會顯示
  [2, kb_shipping]  混合 → 整個換成一個圖示；裡面的引用編號 2 跟著消失
  其他方括號          → 原樣顯示
沒有方括號的 kb_* 不會被處理，會原樣顯示給使用者。
"""
import re

TOKEN = re.compile(r"\[([^\[\]]+)\]")
ARTICLE_KEY = re.compile(r"^kb_[a-z_]+$")


def render(answer, references):
    """回傳 dict：visible（畫面上的文字）、chips、plain_markers、icons、dropped（被圖示吃掉的引用編號）。"""
    refs = None if references is None else {str(r) for r in references}
    out = {"chips": [], "plain_markers": [], "icons": 0, "dropped": []}

    def repl(m):
        items = [s.strip() for s in m.group(1).split(",") if s.strip()]
        if items and all(s.isdigit() for s in items):
            shown = []
            for s in items:
                if refs is not None and s in refs:
                    out["chips"].append(s)
                else:
                    out["plain_markers"].append(s)
                    shown.append(s)
            return f"[{', '.join(shown)}]" if shown else ""      # 對不到來源的編號原樣留在文字裡
        if any(ARTICLE_KEY.match(s) for s in items):
            out["icons"] += 1
            out["dropped"] += [s for s in items if s.isdigit()]
            return ""                                             # 圖示，不是文字
        return m.group(0)

    out["visible"] = re.sub(r"\s{2,}", " ", TOKEN.sub(repl, answer)).strip()
    return out
