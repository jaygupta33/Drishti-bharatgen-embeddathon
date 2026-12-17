"""Mumbai pilot showcase examples, run through the REAL local API (live Param 2 calls; nothing hard-coded or pinned).
Writes docs/demo_examples_mumbai.md with the actual top results. These are SHOWCASE examples, not an evaluation.
  python scripts/demo_examples.py [base_url]
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
MUMBAI = {"scope": "mumbai"}

EXAMPLES = [
    ("discover", "en", "A seaside promenade for an evening walk where people sit on the sea wall and watch the sunset", None),
    ("discover", "hi", "शाम को समुद्र किनारे टहलने की जगह, जहाँ लोग दीवार पर बैठकर सूरज डूबता देखते हैं", None),
    ("recall", "en", "A white mosque out in the sea that you reach by walking along a narrow causeway; at high tide the path goes under water", None),
    ("recall", "mr", "समुद्रात एक दर्गा होता, तिथे जायला अरुंद रस्ता होता आणि भरतीच्या वेळी तो पाण्याखाली जातो", None),
    ("recall", "hinglish", "jungle ke beech pahadi pe purani Buddh gufaayein thi, pathar kaat ke banaye kamre aur ek bada hall", None),
    ("discover", "en", "Heritage buildings with Gothic architecture, stone arches and a clock tower", None),
    ("discover", "mr", "गॉथिक शैलीतील जुन्या दगडी इमारती आणि घड्याळाचा मनोरा", None),
    ("recall", "en", """When I was about ten, my uncle took us on a long local train ride to the north of the city.
We got off and walked for a long time through a forest; there were monkeys everywhere and it was very hot.

At the top of a hill there were many caves cut into the black rock. One was a huge hall with pillars and a round
dome-like shape at the end, and there were small rooms where, my uncle said, monks used to live and study.

I remember water tanks cut into the rock and steps everywhere. I don't remember the name at all.""", None),
]
TWIN = ("Juhu Beach", "Q54859383")


def card(r):
    return f"{r['name']} ({r.get('category_label') or r.get('category')}, {r.get('destination') or r.get('state')})"


def main():
    c = httpx.Client(base_url=BASE, timeout=60)
    lines = ["# Mumbai pilot: showcase examples (real Param 2 requests)", "",
             f"Run {datetime.now(ZoneInfo('Asia/Kolkata')):%d %b %Y %H:%M} IST against `{BASE}`, scope **Mumbai pilot** "
             "(Greater Mumbai boundary as an eligibility filter, then direct cosine). Results are exactly what the API "
             "returned; nothing is pinned or hard-coded. These are **showcase examples, not an evaluation** "
             "(the diagnostic benchmark is `evaluation/mumbai/`). Queries were written by the team (constructed).", ""]
    health = c.get("/api/health").json()
    lines += [f"Index `{health['index']['version']}`, {health['index']['vectors']} vectors.", ""]
    for mode, lang, text, _ in EXAMPLES:
        body = {"query": text, "filters": MUMBAI, "top_k": 5, "lang": "en"}
        r = c.post(f"/api/search/{mode}", json=body)
        r.raise_for_status()
        j = r.json()
        lines += [f"## {mode.title()} · {lang}", "", "> " + text.replace("\n\n", "\n>\n> ").replace("\n", " ").replace(">  ", "> "), ""]
        if j.get("input_tokens"):
            lines += [f"Param 2 input: {j['input_tokens']['used']} tokens of {j['input_tokens']['limit']}.", ""]
        lines += [f"{k}. {card(x)}" for k, x in enumerate(j["results"], 1)] + [""]
        if mode == "recall" and j.get("next_questions"):
            q = j["next_questions"][0]
            ans = "yes" if q["candidates_yes"] >= q["candidates_no"] else "no"
            rr = c.post("/api/search/refine", json={"session_id": j["session_id"], "answers": [{"key": q["key"], "answer": ans}],
                                                     "lang": "en"}).json()
            lines += [f"Refinement question: *{q['text']}* → answered **{ans}** (unknowns are never removed). "
                      f"Candidates: {j['remaining']} → {rr['remaining']}. Top 3 now: " + "; ".join(card(x) for x in rr["results"][:3]), ""]
    ref = c.get("/api/places", params={"q": TWIN[0], "limit": 3}).json()["results"]
    ref = next((x for x in ref if x.get("indexed") is not False), None)
    if ref:
        r = c.post("/api/search/similar", json={"place_id": ref["place_id"], "filters": MUMBAI, "top_k": 5})
        if r.status_code == 200:
            lines += [f"## Place Twin · places like {ref['name']}", "", "(stored Param 2 vector of the reference place; no new model call)", ""]
            lines += [f"{k}. {card(x)}" for k, x in enumerate(r.json()["results"], 1)] + [""]
    (ROOT / "docs" / "demo_examples_mumbai.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
