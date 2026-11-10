"""產生 README 用的兩張圖（各有淺色／深色、英文／中文四個版本），輸出成 SVG。

  p13-leaks-*.svg       每一格是一次執行，標出哪幾次的輸出裡夾著模型的思考過程。資料：p13/leak_counts.json
  p11-threshold-*.svg   每個相似度門檻下，開發題和 held-out 各答對幾題。資料：由 p11 的向量快取即時計算

只用 Python 標準函式庫產生 SVG；第二張圖需要 p11/retrievers.py 的相依套件（numpy、rank_bm25）。
用法（在專案根目錄）：.venv/bin/python docs/make_charts.py
"""
import json, os, sys
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs")
FONT = 'system-ui, -apple-system, "Segoe UI", "Noto Sans CJK TC", "PingFang TC", "Microsoft JhengHei", sans-serif'

THEME = {
    "light": dict(surface="#fcfcfb", border="#e1e0d9", ink="#0b0b0b", ink2="#52514e", muted="#898781",
                  grid="#e1e0d9", axis="#c3c2b7", s1="#2a78d6", s2="#eb6834", off="#e1e0d9"),
    "dark": dict(surface="#1a1a19", border="#2c2c2a", ink="#f0efec", ink2="#c3c2b7", muted="#898781",
                 grid="#2c2c2a", axis="#383835", s1="#3987e5", s2="#d95926", off="#2c2c2a"),
}

def text(x, y, s, fill, size=12, anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')

def frame(w, h, t, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family=\'{FONT}\' role="img" aria-label="{escape(label)}">\n'
            f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="8" fill="{t["surface"]}" stroke="{t["border"]}"/>\n'
            + "\n".join(body) + "\n</svg>\n")

# ---------------------------------------------------------------- p13：洩漏集中在哪幾題
EN_LABEL = {
    "d01": "API rate limit per minute", "d02": "Password reset link expiry", "d03": "Cancel an order",
    "d04": "How long to get my money back", "d05": "When will my package arrive",
    "d06": "Laptop factory fault: free repair?", "d07": "Can I pay by card", "d08": "Reset link does nothing",
    "d09": "Wrong street, change the address", "d10": "Do you sell gift cards", "d11": "Loyalty points programme",
    "d12": "Pick up in store", "h13": "E-invoice email", "h14": "Support hours", "h15": "Exchange unopened items",
    "h16": "Send it back for a refund", "h17": "How fast do you deliver", "h18": "Cap on API calls",
    "h19": "Close my account for good", "h20": "Login link expired", "h21": "Wrong size, can I swap it",
    "h22": "Price-match competitors", "h23": "Pay in instalments", "h24": "Ship to Japan",
}
P13 = {
    "en": dict(title="Every leak came from 3 of 24 questions",
               sub1="p13 · each square is one run: 24 questions × 10 runs × 3 variants = 720 outputs.",
               sub2="The guard column shows its first output, before blocking. Squares are sorted within a group.",
               groups=["Control", "Prompt fix", "Guard, first output"],
               on="model's deliberation in the output", off="clean", of="of"),
    "zh": dict(title="洩漏全部來自 24 題裡的 3 題",
               sub1="p13 · 每一格是一次執行：24 題 × 10 次 × 3 個版本 = 720 筆輸出。",
               sub2="「加防護」那一欄畫的是被擋下之前的第一次輸出。同一組裡的格子經過排序，不代表執行順序。",
               groups=["對照組", "改提示", "加防護（第一次輸出）"],
               on="輸出裡有模型的思考過程", off="乾淨", of="／"),
}
VARIANTS = ["對照組", "改提示", "加防護"]

def chart_leaks(lang, theme):
    t, L = THEME[theme], P13[lang]
    qs = json.load(open(os.path.join(ROOT, "p13", "leak_counts.json"), encoding="utf-8"))["questions"]
    order = sorted(qs, key=lambda i: (-sum(qs[i]["leaked_first_outputs"].values()), i))
    W, left, top, cell, gap, ggap, row = 760, 262, 104, 11, 2, 16, 15
    gw = 10 * cell + 9 * gap
    H = top + len(order) * row + 48
    b = [text(24, 34, L["title"], t["ink"], 16, weight=600), text(24, 56, L["sub1"], t["ink2"]),
         text(24, 73, L["sub2"], t["ink2"])]
    for g, name in enumerate(L["groups"]):
        b.append(text(left + g * (gw + ggap), top - 10, name, t["muted"], 11))
    total = 0
    for r, qid in enumerate(order):
        y = top + r * row
        q = qs[qid]; leaks = sum(q["leaked_first_outputs"].values()); runs = sum(q["runs"].values()); total += leaks
        label = q["query"] if lang == "zh" else EN_LABEL[qid]
        b.append(text(left - 14, y + cell - 1, label, t["ink"] if leaks else t["ink2"], 12, "end"))
        for g, v in enumerate(VARIANTS):
            k = q["leaked_first_outputs"][v]
            for c in range(q["runs"][v]):
                x = left + g * (gw + ggap) + c * (cell + gap)
                b.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{t["s1"] if c < k else t["off"]}"/>')
        if leaks:
            b.append(text(left + 3 * gw + 2 * ggap + 12, y + cell - 1, f"{leaks} {L['of']} {runs}", t["ink"], 12, weight=600))
    ly = top + len(order) * row + 22
    b += [f'<rect x="{left}" y="{ly - 10}" width="{cell}" height="{cell}" rx="2" fill="{t["s1"]}"/>',
          text(left + 18, ly, L["on"], t["ink2"]),
          f'<rect x="{left + 250}" y="{ly - 10}" width="{cell}" height="{cell}" rx="2" fill="{t["off"]}"/>',
          text(left + 268, ly, L["off"], t["ink2"])]
    assert total == 12, total
    return frame(W, H, t, b, L["title"])

# ---------------------------------------------------------------- p11：門檻與分數
P11 = {
    "en": dict(title="Two thresholds tied on dev; held-out differed by three questions",
               sub1="p11 · bge-m3 semantic search: questions answered correctly, out of 12, at each similarity threshold.",
               sub2="The threshold was chosen on dev only. The held-out line was computed afterwards, as a diagnosis.",
               dev="Dev", held="Held-out", x="similarity threshold", chosen="chosen on dev: 0.65", tie="tie on dev"),
    "zh": dict(title="開發題分不出高下的兩個門檻，在 held-out 差了 3 題",
               sub1="p11 · bge-m3 語意搜尋：在每個相似度門檻下答對的題數（滿分 12）。",
               sub2="門檻只用開發題決定。Held-out 那條線是事後才算的，只用來診斷。",
               dev="開發題", held="Held-out", x="相似度門檻", chosen="開發題選出的門檻：0.65", tie="開發題同分"),
}

def sweep():
    sys.path.insert(0, os.path.join(ROOT, "p11"))
    import retrievers as R
    qs = json.load(open(os.path.join(ROOT, "p11", "questions.json"), encoding="utf-8"))
    grid = [round(0.45 + 0.05 * i, 2) for i in range(8)]
    score = lambda s, th: sum(R.retrieve(q["query"], "semantic", model="bge-m3", threshold=th)[0] == q["gold"]
                              for q in qs if q["set"] == s)
    return grid, [score("dev", th) for th in grid], [score("heldout", th) for th in grid]

def chart_threshold(lang, theme, data):
    t, L = THEME[theme], P11[lang]
    grid, dev, held = data
    W, H, x0, x1, y0, y1 = 760, 380, 64, 620, 300, 116
    X = lambda i: x0 + i * (x1 - x0) / (len(grid) - 1)
    Y = lambda v: y0 - v * (y0 - y1) / 12
    b = [text(24, 34, L["title"], t["ink"], 16, weight=600), text(24, 56, L["sub1"], t["ink2"]),
         text(24, 73, L["sub2"], t["ink2"])]
    for v in (0, 3, 6, 9, 12):
        b.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(v)}" y2="{Y(v)}" stroke="{t["axis"] if v == 0 else t["grid"]}" stroke-width="1"/>')
        b.append(text(x0 - 10, Y(v) + 4, str(v), t["muted"], 11, "end"))
    for i, th in enumerate(grid):
        b.append(text(X(i), y0 + 20, f"{th:.2f}", t["muted"], 11, "middle"))
    b.append(text((x0 + x1) / 2, y0 + 42, L["x"], t["muted"], 11, "middle"))
    ci, ti = grid.index(0.65), grid.index(0.6)
    b.append(f'<line x1="{X(ci)}" x2="{X(ci)}" y1="{y1 - 14}" y2="{y0}" stroke="{t["axis"]}" stroke-width="1"/>')
    b.append(text(X(ci) + 8, y1 - 6, L["chosen"], t["ink2"], 11))
    b.append(text(X(ti) - 18, y1 - 6, L["tie"], t["ink2"], 11, "end"))
    for series, color in ((dev, t["s1"]), (held, t["s2"])):
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(series))
        b.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    for series, color in ((dev, t["s1"]), (held, t["s2"])):
        for i, v in enumerate(series):
            b.append(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="4" fill="{color}" stroke="{t["surface"]}" stroke-width="2"/>')
    # 只標出要講的四個點：0.60 兩條線同分，0.65 分開
    assert dev[ti] == held[ti] and dev[ci] != held[ci]
    b.append(text(X(ti), Y(dev[ti]) - 12, f"{dev[ti]}", t["ink"], 12, "middle", 600))
    b.append(text(X(ci) + 10, Y(dev[ci]) - 8, f"{dev[ci]}", t["ink"], 12, "start", 600))
    b.append(text(X(ci) + 10, Y(held[ci]) + 16, f"{held[ci]}", t["ink"], 12, "start", 600))
    # 線尾直接標名字，另外在右上角放圖例
    b.append(text(x1 + 14, Y(dev[-1]) - 2, L["dev"], t["ink2"], 12))
    b.append(text(x1 + 14, Y(held[-1]) + 10, L["held"], t["ink2"], 12))
    lx, ly = x1 + 14, y1 + 2
    for k, (name, color) in enumerate(((L["dev"], t["s1"]), (L["held"], t["s2"]))):
        b.append(f'<line x1="{lx}" x2="{lx + 16}" y1="{ly + k * 18}" y2="{ly + k * 18}" stroke="{color}" stroke-width="2" stroke-linecap="round"/>')
        b.append(text(lx + 22, ly + k * 18 + 4, name, t["ink2"], 12))
    return frame(W, H, t, b, L["title"])

if __name__ == "__main__":
    data = sweep()
    print("門檻", data[0], "\n開發題", data[1], "\nheld-out", data[2])
    for lang in ("en", "zh"):
        for theme in ("light", "dark"):
            for name, svg in ((f"p13-leaks-{lang}-{theme}.svg", chart_leaks(lang, theme)),
                              (f"p11-threshold-{lang}-{theme}.svg", chart_threshold(lang, theme, data))):
                open(os.path.join(OUT, name), "w", encoding="utf-8").write(svg)
                print("寫入 docs/" + name)
