"""Deterministic place-name detection in a query (no model, no transliteration).

Finds mentions of the 8 covered states (fixed multilingual name table) and of indexed destination towns
(their names and stored multilingual aliases). The result is ONLY a suggestion: the API returns it, the UI
asks "Detected location: X. Search near X?", and nothing is filtered until the user confirms.
Mentions near an uncertainty word ("maybe", "शायद", "कदाचित", "ஒருவேளை", an "or" between places...)
are marked uncertain so the UI phrases them as a reversible suggestion.
The query text is processed in memory and never logged.
"""
from __future__ import annotations

import re
import threading
import unicodedata

from ..db import connect

STATE_NAMES = {
    "Maharashtra": ["maharashtra", "महाराष्ट्र", "மகாராஷ்டிரா", "maharastra"],
    "Kerala": ["kerala", "केरल", "केरळ", "கேரளா", "கேரளம்"],
    "Karnataka": ["karnataka", "कर्नाटक", "கர்நாடகா", "கர்நாடகம்"],
    "Tamil Nadu": ["tamil nadu", "tamilnadu", "तमिलनाडु", "तमिल नाडु", "तामिळनाडू", "तमिळनाडू", "தமிழ்நாடு", "தமிழகம்"],
    "Rajasthan": ["rajasthan", "राजस्थान", "ராஜஸ்தான்", "இராஜஸ்தான்"],
    "Uttarakhand": ["uttarakhand", "uttaranchal", "उत्तराखंड", "उत्तराखण्ड", "உத்தராகண்ட்"],
    "Himachal Pradesh": ["himachal pradesh", "himachal", "हिमाचल प्रदेश", "हिमाचल", "இமாச்சலப் பிரதேசம்", "இமாச்சல்"],
    "Goa": ["goa", "गोवा", "गोव्या", "गोआ", "கோவா"],
}
UNCERTAIN = ["maybe", "perhaps", "probably", "possibly", "i think", "not sure", "might be", "may be", "or",
             "shayad", "lagta hai", "pata nahi",
             "शायद", "लगता है", "पता नहीं", "संभवतः", "या",
             "कदाचित", "बहुतेक", "वाटतं", "वाटते", "नक्की नाही", "किंवा",
             "ஒருவேளை", "இருக்கலாம்", "அல்லது", "தெரியவில்லை"]
WINDOW = 30  # characters around a mention searched for an uncertainty word
MIN_LATIN = 4
_STOP_LATIN = {"fort", "lake", "beach", "temple", "falls", "hill", "hills", "north", "south", "east", "west", "central",
               "old", "new", "city", "town", "palace", "point", "island"}
# Devanagari/Tamil postpositions attach to names ("मुंबईजवळ", "गोव्यात"): allow trailing letters after a
# native-script name of 3+ characters, but never inside a word (left boundary is always enforced).
_NATIVE = re.compile(r"[ऀ-ॿ஀-௿]")


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).casefold()
    return re.sub(r"\s+", " ", s).strip()


class _Gazetteer:
    def __init__(self):
        self.lock = threading.Lock()
        self.entries = None  # list of (pattern, record)

    def load(self):
        with self.lock:
            if self.entries is not None:
                return
            entries = []
            for state, names in STATE_NAMES.items():
                for n in names:
                    entries.append((n, {"type": "state", "name": state, "state": state, "place_id": None}))
            conn = connect()
            dests = {r[0]: (r[1], r[2]) for r in conn.execute(
                "SELECT place_id, name, state FROM places WHERE record_kind='destination' AND name NOT LIKE '%/%'")}
            for pid, (name, state) in dests.items():
                names = {name}
                names |= {r[0] for r in conn.execute(
                    "SELECT text FROM aliases WHERE place_id=? AND kind IN ('primary','wikidata_label','wikidata_alias','osm_name')", (pid,))}
                for n in names:
                    f = fold(n)
                    if not f or "/" in f:
                        continue
                    if not _NATIVE.search(f) and (len(f) < MIN_LATIN or f in _STOP_LATIN):
                        continue
                    if _NATIVE.search(f) and len(f) < 3:
                        continue
                    entries.append((f, {"type": "destination", "name": name, "state": state, "place_id": pid}))
            conn.close()
            # longest names first so "himachal pradesh" wins over "himachal"
            entries.sort(key=lambda e: -len(e[0]))
            self.entries = entries

    def reset(self):
        with self.lock:
            self.entries = None


GAZ = _Gazetteer()


def _uncertain_near(q: str, start: int, end: int) -> bool:
    lo, hi = max(0, start - WINDOW), min(len(q), end + WINDOW)
    ctx = q[lo:start] + " " + q[end:hi]
    for w in UNCERTAIN:
        if _NATIVE.search(w):
            if re.search(r"(?<![\u0900-\u097F\u0B80-\u0BFF])" + re.escape(w) + r"(?![\u0900-\u097F\u0B80-\u0BFF])", ctx):
                return True
        elif re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", ctx):
            return True
    return False


def detect(query: str, limit: int = 3) -> list[dict]:
    """Return up to `limit` location mentions, each {type, name, state, place_id, matched, certainty}."""
    GAZ.load()
    q = fold(query)
    taken: list[tuple[int, int]] = []
    found: dict[tuple, dict] = {}
    for pat, rec in GAZ.entries:
        native = bool(_NATIVE.search(pat))
        if native:
            rx = r"(?<![ऀ-ॿ஀-௿\w])" + re.escape(pat)
        else:
            rx = r"(?<![\w])" + re.escape(pat) + r"(?:'s)?(?![\w])"
        for m in re.finditer(rx, q):
            s, e = m.span()
            if any(not (e <= a or s >= b) for a, b in taken):
                continue
            taken.append((s, e))
            key = (rec["type"], rec["name"], rec["state"])
            cert = "uncertain" if _uncertain_near(q, s, e) else "stated"
            prev = found.get(key)
            if prev is None or (prev["certainty"] == "uncertain" and cert == "stated"):
                found[key] = {**rec, "matched": m.group(0), "certainty": cert, "_pos": s}
    out = sorted(found.values(), key=lambda r: r["_pos"])[:limit]
    for r in out:
        r.pop("_pos", None)
    # mentions in two or more different states: the user has not settled on one -> all uncertain
    if len({r["state"] for r in out}) > 1:
        for r in out:
            r["certainty"] = "uncertain"
    return out
