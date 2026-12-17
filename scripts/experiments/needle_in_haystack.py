"""Priority 3: needle-in-a-haystack diagnostic for Param 2 Embedding (SYNTHETIC DIAGNOSTIC, not user data).

Documents: real, licensed place descriptions from Drishti's index on neutral topics (museums, parks; filtered so they do
not mention any clue word) used as fixed distractor text, plus ONE synthetic identifying clue sentence inserted at the
beginning, middle or end. Lengths ~128 / 512 / 1024 / 1800 tokens (API-reported counts are recorded).
Candidate set for every (length, position): 4 clue documents (each with a different filler and a different clue) +
4 controls (the same 4 fillers at the same length, no clue). A query describing clue k should rank document k first.
Queries: one per clue in English, Hindi, Marathi, Tamil and Hinglish (romanised Hindi), written by the assistant
(constructed; clearly synthetic). Queries use the production instruction; documents use none (as in production).

Outputs: docs/evidence/needle_results.json, docs/evidence/needle_heatmap.svg
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import EmbeddingCache, Param2Client, text_hash  # noqa: E402

CLUES = [
    {"key": "mirror_ceiling",
     "doc": "Its most famous feature is a temple ceiling covered with thousands of tiny pieces of mirror that sparkle in lamplight.",
     "q": {"en": "a temple where the ceiling was covered with thousands of tiny mirrors",
           "hi": "एक मंदिर जिसकी छत हज़ारों छोटे-छोटे शीशों से ढकी थी",
           "mr": "एक मंदिर ज्याचे छत हजारो छोट्या आरशांनी मढवलेले होते",
           "ta": "கூரை முழுவதும் ஆயிரக்கணக்கான சிறிய கண்ணாடிகளால் மூடப்பட்ட ஒரு கோயில்",
           "hinglish": "ek mandir jiski chhat hazaaron chhote sheeshon se dhaki thi"}},
    {"key": "railway_waterfall",
     "doc": "A railway line crosses on a bridge directly in front of the waterfall, so trains pass through the spray.",
     "q": {"en": "a waterfall where trains pass on a bridge right in front of the falling water",
           "hi": "एक झरना जिसके ठीक सामने पुल पर से ट्रेन गुज़रती है",
           "mr": "एक धबधबा ज्याच्या अगदी समोरून पुलावरून रेल्वे जाते",
           "ta": "அருவியின் முன்னால் பாலத்தின் மேல் ரயில் செல்லும் ஒரு நீர்வீழ்ச்சி",
           "hinglish": "ek waterfall jiske saamne bridge pe train guzarti hai"}},
    {"key": "tidal_island_fort",
     "doc": "At low tide visitors walk across the wet sand to reach the small fort on the island; at high tide it is cut off by the sea.",
     "q": {"en": "a fort on a small island that you can walk to across the sand only at low tide",
           "hi": "समुद्र में एक छोटा किला जहाँ भाटे के समय रेत पर पैदल चलकर पहुँचते हैं",
           "mr": "समुद्रातील एक छोटा किल्ला जिथे ओहोटीच्या वेळी वाळूतून चालत जाता येते",
           "ta": "கடல் வற்றும் நேரத்தில் மணலில் நடந்து செல்லக்கூடிய ஒரு சிறிய தீவுக் கோட்டை",
           "hinglish": "samundar mein ek chhota kila jahan low tide mein ret pe chal ke jaate hain"}},
    {"key": "deep_stepwell",
     "doc": "The site is a deep stepwell with seven storeys of carved stone galleries descending to the water.",
     "q": {"en": "a very deep stepwell with many storeys of carved stone galleries going down to the water",
           "hi": "एक बहुत गहरी बावड़ी जिसमें पानी तक उतरती नक्काशीदार पत्थर की कई मंज़िलें थीं",
           "mr": "पाण्यापर्यंत उतरणाऱ्या कोरीव दगडी मजल्यांची एक खोल पायविहीर",
           "ta": "தண்ணீர் வரை இறங்கும் செதுக்கப்பட்ட கல் அடுக்குகள் கொண்ட ஆழமான படிக்கிணறு",
           "hinglish": "ek bahut gehri baoli jismein paani tak utarti nakkashidar patthar ki kai manzilein thi"}},
]
BANNED = ("mirror", "railway", "train", "waterfall", "falls", "tide", "island", "fort", "stepwell", "step well")
LENGTHS = (128, 512, 1024, 1800)
POSITIONS = ("beginning", "middle", "end")
CPT = 3.36  # English chars per API token, measured in test_context_length.py (6045 chars -> 1800 tokens)


def fillers(n: int, chars: int):
    db = sqlite3.connect(ROOT / "data" / "pata.sqlite")
    texts = [r[0] for r in db.execute("SELECT embed_text FROM places WHERE coverage_tier='rich' AND category IN "
                                      "('museum','park','market') ORDER BY place_id")]
    texts = [t for t in texts if not any(b in t.lower() for b in BANNED)]
    out = []
    for i in range(n):  # disjoint slices of the neutral corpus, one per candidate slot
        pool = texts[i::n]
        s = ""
        for t in pool:
            s += t + " "
            if len(s) >= chars:
                break
        if len(s) < chars:
            raise SystemExit(f"not enough neutral filler for {chars} chars")
        out.append(s[:chars].rsplit(" ", 1)[0].rstrip(",;") + ".")
    return out


def place(filler: str, clue: str, pos: str) -> str:
    if pos == "beginning":
        return clue + " " + filler
    if pos == "end":
        return filler + " " + clue
    sents = filler.split(". ")
    h = len(sents) // 2
    return ". ".join(sents[:h]) + ". " + clue + " " + ". ".join(sents[h:])


def svg_heatmap(grid, path):
    cw, ch, x0, y0 = 120, 46, 150, 70
    cells = []
    for i, L in enumerate(LENGTHS):
        for j, p in enumerate(POSITIONS):
            v = grid[(L, p)]
            g = int(255 - 180 * v)
            cells.append(f'<rect x="{x0 + j * cw}" y="{y0 + i * ch}" width="{cw - 2}" height="{ch - 2}" fill="rgb({g},{min(255, g + 40)},255)"/>'
                         f'<text x="{x0 + j * cw + cw / 2}" y="{y0 + i * ch + ch / 2 + 5}" text-anchor="middle" font-size="15" '
                         f'fill="{"#fff" if v > 0.6 else "#111"}">{v:.2f}</text>')
    cols = "".join(f'<text x="{x0 + j * cw + cw / 2}" y="{y0 - 10}" text-anchor="middle" font-size="13">{p}</text>' for j, p in enumerate(POSITIONS))
    rows = "".join(f'<text x="{x0 - 10}" y="{y0 + i * ch + ch / 2 + 5}" text-anchor="end" font-size="13">~{L} tokens</text>' for i, L in enumerate(LENGTHS))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{x0 + 3 * cw + 20}" height="{y0 + len(LENGTHS) * ch + 40}" '
           f'font-family="sans-serif"><text x="10" y="24" font-size="15" font-weight="bold">Needle-in-a-haystack: MRR of the '
           f'clue document (Param 2, 5 languages x 4 clues, 8 candidates)</text><text x="10" y="44" font-size="12">'
           f'Synthetic diagnostic. Rows: document length; columns: clue position.</text>{cols}{rows}{"".join(cells)}</svg>')
    path.write_text(svg)


def main():
    c = Param2Client(db_path=ROOT / "data" / "pata.sqlite")
    cache = EmbeddingCache()
    instr = config.PARAM2_QUERY_INSTRUCTION
    langs = list(CLUES[0]["q"])
    qtexts = [(k, l, cl["q"][l]) for k, cl in enumerate(CLUES) for l in langs]
    qv = {}
    for k, l, t in qtexts:
        h = text_hash("NEEDLEQ\x00" + (instr or "") + "\x00" + t)
        v = cache.get(h)
        if v is None:
            v = c.embed_query(t, purpose="experiment_needle_query", instruction=instr)
            cache.put(h, v)
        qv[(k, l)] = v
    results, grid, tokens = [], {}, {}
    for L in LENGTHS:
        fl = fillers(len(CLUES), int((L - 25) * CPT))
        controls = c.embed_documents(fl, purpose="experiment_needle_docs", cache=cache)
        for pos in POSITIONS:
            docs = [place(fl[k], CLUES[k]["doc"], pos) for k in range(len(CLUES))]
            D = c.embed_documents(docs, purpose="experiment_needle_docs", cache=cache)
            cand = np.vstack([D, controls])  # 0..3 clue docs, 4..7 controls
            rr = []
            for (k, l), v in qv.items():
                s = cand @ v
                order = np.argsort(-s, kind="stable")
                rank = int(np.where(order == k)[0][0]) + 1
                rr.append(1 / rank)
                results.append({"length": L, "position": pos, "clue": CLUES[k]["key"], "lang": l, "rank": rank,
                                "target_minus_control": round(float(s[k] - s[4 + k]), 4),
                                "target_minus_best_other": round(float(s[k] - np.max(np.delete(s, k))), 4)})
            grid[(L, pos)] = float(np.mean(rr))
            tokens[(L, pos)] = {"doc_chars": [len(d) for d in docs]}
    def agg(sel):
        r = [x["rank"] for x in sel]
        return {"n": len(r), "hit@1": round(np.mean([x == 1 for x in r]), 3), "hit@5": round(np.mean([x <= 5 for x in r]), 3),
                "mrr": round(float(np.mean([1 / x for x in r])), 3),
                "mean_target_minus_control": round(float(np.mean([x["target_minus_control"] for x in sel])), 4)}
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "label": "SYNTHETIC DIAGNOSTIC: constructed clue sentences and assistant-written queries; real place "
                    "descriptions used only as neutral distractor text. Not user memories, not an evaluation of Drishti's data.",
           "query_instruction": instr, "candidates_per_query": 8, "chance_mrr": round(float(np.mean([1 / r for r in range(1, 9)])), 3),
           "by_length_position": {f"{L}/{p}": agg([x for x in results if x["length"] == L and x["position"] == p])
                                  for L in LENGTHS for p in POSITIONS},
           "by_length": {str(L): agg([x for x in results if x["length"] == L]) for L in LENGTHS},
           "by_position": {p: agg([x for x in results if x["position"] == p]) for p in POSITIONS},
           "by_language": {l: agg([x for x in results if x["lang"] == l]) for l in langs},
           "by_language_length": {f"{l}/{L}": agg([x for x in results if x["lang"] == l and x["length"] == L])
                                  for l in langs for L in LENGTHS},
           "rows": results}
    (ROOT / "docs/evidence" / "needle_results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    svg_heatmap(grid, ROOT / "docs/evidence" / "needle_heatmap.svg")
    for k in ("by_length", "by_position", "by_language"):
        print(k, json.dumps(out[k]))
    print("grid MRR", {f"{L}/{p}": round(v, 3) for (L, p), v in grid.items()})


if __name__ == "__main__":
    main()
