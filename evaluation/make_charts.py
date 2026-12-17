"""Draw the evaluation charts as static SVG files (no plotting library needed) from the result JSON files.

Usage:  .venv/bin/python evaluation/make_charts.py
Output: evaluation/charts/*.svg   (re-run after re-running the evaluation)
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation/charts"
BLUE, ORANGE, GREY = "#257de0", "#f47230", "#b5b5b5"   # Drishti, keyword, other baselines
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
FONT = "font-family='-apple-system,Segoe UI,Helvetica,Arial,sans-serif'"


def svg(w, h, body, title):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' role='img' "
            f"aria-label='{escape(title)}'><rect width='{w}' height='{h}' fill='{SURF}' rx='8'/>{body}</svg>")


def text(x, y, s, size=13, fill=INK, anchor="start", weight="400"):
    return f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' fill='{fill}' text-anchor='{anchor}' font-weight='{weight}'>{escape(str(s))}</text>"


def bar_v(x, base, w, h, color):
    """Vertical bar, 4px rounded top anchored on the baseline."""
    if h <= 0:
        return ""
    r = min(4, h, w / 2)
    return (f"<path d='M{x:.1f},{base:.1f} V{base - h + r:.1f} Q{x:.1f},{base - h:.1f} {x + r:.1f},{base - h:.1f} "
            f"H{x + w - r:.1f} Q{x + w:.1f},{base - h:.1f} {x + w:.1f},{base - h + r:.1f} V{base:.1f} Z' fill='{color}'/>")


def bar_h(x0, y, w, h, color):
    """Horizontal bar, 4px rounded end, anchored on the left baseline."""
    if w <= 0:
        return ""
    r = min(4, w, h / 2)
    return (f"<path d='M{x0:.1f},{y:.1f} H{x0 + w - r:.1f} Q{x0 + w:.1f},{y:.1f} {x0 + w:.1f},{y + r:.1f} "
            f"V{y + h - r:.1f} Q{x0 + w:.1f},{y + h:.1f} {x0 + w - r:.1f},{y + h:.1f} H{x0:.1f} Z' fill='{color}'/>")


def legend(x, y, items):
    out, cx = "", x
    for label, color in items:
        out += f"<rect x='{cx}' y='{y - 10}' width='12' height='12' rx='3' fill='{color}'/>" + text(cx + 18, y, label, 13, INK2)
        cx += 26 + 7.4 * len(label)
    return out


def grouped_vertical(title, subtitle, groups, series, fname, w=760, h=380):
    """groups: list of labels; series: list of (name, color, values)."""
    left, right, top, bottom = 56, 20, 92, 48
    pw, ph = w - left - right, h - top - bottom
    base = top + ph
    body = text(20, 30, title, 17, INK, weight="700") + text(20, 52, subtitle, 13, INK2)
    body += legend(20, 78, [(n, c) for n, c, _ in series])
    for t in (0, .25, .5, .75, 1):
        y = base - t * ph
        body += f"<line x1='{left}' x2='{w - right}' y1='{y:.1f}' y2='{y:.1f}' stroke='{GRID if t else AXIS}' stroke-width='1'/>"
        body += text(left - 8, y + 4, f"{t:.2f}".rstrip('0').rstrip('.') if t not in (0, 1) else str(int(t)), 12, INK2, "end")
    gw = pw / len(groups)
    bw = min(46, (gw - 24) / len(series) - 2)
    for gi, g in enumerate(groups):
        gx = left + gi * gw + (gw - (bw + 2) * len(series) + 2) / 2
        for si, (_, color, vals) in enumerate(series):
            v = vals[gi]
            x = gx + si * (bw + 2)
            body += bar_v(x, base, bw, v * ph, color)
            body += text(x + bw / 2, base - v * ph - 6, f"{v:.2f}", 12, INK, "middle", "600")
        body += text(left + gi * gw + gw / 2, base + 22, g, 13, INK2, "middle")
    (OUT / fname).write_text(svg(w, h, body, title))


def horizontal_pairs(title, subtitle, rows, series, fname, w=760):
    """rows: list of (label, [v_series0, v_series1]); value labels on the first series only (table in README)."""
    row_h, top, left, right = 22, 96, 176, 56
    h = top + row_h * len(rows) + 40
    pw = w - left - right
    body = text(20, 30, title, 17, INK, weight="700") + text(20, 52, subtitle, 13, INK2)
    body += legend(20, 78, [(n, c) for n, c in series])
    for t in (0, .25, .5, .75, 1):
        x = left + t * pw
        body += f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top - 6}' y2='{top + row_h * len(rows)}' stroke='{GRID if t else AXIS}'/>"
        body += text(x, top + row_h * len(rows) + 18, f"{t:g}", 12, INK2, "middle")
    bh = (row_h - 6) / 2
    for i, (label, vals) in enumerate(rows):
        y = top + i * row_h
        body += text(left - 10, y + row_h / 2 + 2, label, 12.5, INK, "end")
        for si, (_, color) in enumerate(series):
            body += bar_h(left, y + 2 + si * (bh + 1), vals[si] * pw, bh, color)
        body += text(left + vals[0] * pw + 6, y + 2 + bh - 1, f"{vals[0]:.2f}", 11, INK, "start", "600")
        body += text(left + vals[1] * pw + 6, y + 2 + 2 * bh + 1, f"{vals[1]:.2f}", 10.5, INK2)
    (OUT / fname).write_text(svg(w, h, body, title))


def methods_bars(title, subtitle, rows, fname, w=760):
    row_h, top, left, right = 34, 70, 250, 60
    h = top + row_h * len(rows) + 36
    pw = w - left - right
    vmax = 0.5
    body = text(20, 30, title, 17, INK, weight="700") + text(20, 52, subtitle, 13, INK2)
    for t in (0, .1, .2, .3, .4, .5):
        x = left + t / vmax * pw
        body += f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top - 6}' y2='{top + row_h * len(rows)}' stroke='{GRID if t else AXIS}'/>"
        body += text(x, top + row_h * len(rows) + 18, f"{t:g}", 12, INK2, "middle")
    for i, (label, v, color) in enumerate(rows):
        y = top + i * row_h
        body += text(left - 10, y + row_h / 2 + 4, label, 13, INK, "end", "700" if color == BLUE else "400")
        body += bar_h(left, y + 6, v / vmax * pw, row_h - 12, color)
        body += text(left + v / vmax * pw + 6, y + row_h / 2 + 4, f"{v:.3f}", 12, INK, "start", "600")
    (OUT / fname).write_text(svg(w, h, body, title))


def main():
    OUT.mkdir(exist_ok=True)
    R = json.loads((ROOT / "evaluation/test_queries_results.json").read_text())["summary"]
    L = json.loads((ROOT / "evaluation/languages22/eval_results.json").read_text())["summary"]
    B = json.loads((ROOT / "evaluation/baseline_comparison.json").read_text())["results"]["all"]

    keys = ["hit@1", "hit@3", "hit@5", "hit@10", "mrr"]
    grouped_vertical("Mumbai test queries: how often Drishti was right",
                     "32 queries in English, Hindi, Marathi and Hinglish · website default settings · higher is better",
                     ["Hit@1", "Hit@3", "Hit@5", "Hit@10", "MRR"],
                     [("Drishti (Param 2)", BLUE, [R["all"]["drishti"][k] for k in keys]),
                      ("Keyword search", ORANGE, [R["all"]["keyword"][k] for k in keys])], "mumbai_scores.svg")

    langs = [("en", "English"), ("hi", "Hindi"), ("mr", "Marathi"), ("hinglish", "Hinglish")]
    grouped_vertical("Mumbai test queries by language (MRR)",
                     "Keyword search finds nothing in Hindi or Marathi; Drishti works across scripts",
                     [f"{n} ({R[c]['drishti']['n']})" for c, n in langs],
                     [("Drishti (Param 2)", BLUE, [R[c]["drishti"]["mrr"] for c, _ in langs]),
                      ("Keyword search", ORANGE, [R[c]["keyword"]["mrr"] for c, _ in langs])], "mumbai_by_language.svg")

    rows = sorted(((v["name"], [v["param2"]["mrr"], v["keyword"]["mrr"]]) for v in L.values()), key=lambda r: -r[1][0])
    horizontal_pairs("All 22 languages + English: MRR per language",
                     "10 Mumbai queries per language · sorted by Drishti's score",
                     rows, [("Drishti (Param 2)", BLUE), ("Keyword search", ORANGE)], "languages22_mrr.svg")

    langs22 = [v for k, v in L.items() if k != "en"]
    avg = lambda s, k: sum(v[s][k] for v in langs22) / len(langs22)
    grouped_vertical("22 Indian languages: average scores",
                     "220 queries (10 per language) · higher is better",
                     ["Hit@1", "Hit@3", "Hit@10", "MRR"],
                     [("Drishti (Param 2)", BLUE, [avg("param2", k) for k in ("hit@1", "hit@3", "hit@10", "mrr")]),
                      ("Keyword search", ORANGE, [avg("keyword", k) for k in ("hit@1", "hit@3", "hit@10", "mrr")])],
                     "languages22_average.svg", w=640)

    methods_bars("Harder mixed set: Drishti vs non-AI search methods (MRR)",
                 "62 queries (half are paraphrased real travel memories) · same places, filters and queries",
                 [("Drishti (Param 2 Embedding)", B["param2"]["mrr"], BLUE), ("BM25 keyword ranking", B["bm25"]["mrr"], GREY),
                  ("TF-IDF keyword matching", B["tfidf"]["mrr"], GREY), ("Fuzzy character matching", B["char3"]["mrr"], GREY),
                  ("Regex name matching", B["regex_name"]["mrr"], GREY)], "methods_mrr.svg")
    print("wrote", sorted(p.name for p in OUT.glob("*.svg")))


if __name__ == "__main__":
    main()
