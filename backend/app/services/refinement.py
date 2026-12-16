"""Clue refinement: three-state evidence (verified yes / verified no / unknown).

- Ranking order is never changed by clues; it stays direct cosine order.
- A non-strict answer only annotates candidates (matched / contradicted / unknown).
- A strict answer removes only candidates whose stored, sourced attribute CONTRADICTS it.
  Unknown attributes are never removed.
- Question order: deterministic coverage-weighted balance (spec 7.2 P1 formula); no model.
"""
from __future__ import annotations

from .places import attributes_all
from .taxonomy import QUESTIONS

ANS = {"yes": True, "no": False}


def clue_status(pid: str, answers: list[dict]) -> dict:
    attrs = attributes_all().get(pid, {})
    matched, contradicted, unknown = [], [], []
    for a in answers:
        if a["answer"] not in ANS:
            continue
        v = attrs.get(a["key"], {}).get("value")
        if v is None:
            unknown.append(a["key"])
        elif v == ANS[a["answer"]]:
            matched.append(a["key"])
        else:
            contradicted.append(a["key"])
    return {"matched": matched, "contradicted": contradicted, "unknown": unknown}


def apply(pool: list[str], answers: list[dict]) -> tuple[list[str], list[str]]:
    """Returns (kept, removed_by_strict_contradiction)."""
    strict = [a for a in answers if a.get("strict") and a["answer"] in ANS]
    if not strict:
        return pool, []
    attrs = attributes_all()
    kept, removed = [], []
    for pid in pool:
        bad = any(attrs.get(pid, {}).get(a["key"], {}).get("value") not in (None, ANS[a["answer"]]) for a in strict)
        (removed if bad else kept).append(pid)
    return kept, removed


def next_questions(pool: list[str], answered: set[str], lang: str = "en", n: int = 3) -> list[dict]:
    attrs = attributes_all()
    total = len(pool)
    if total == 0:
        return []
    scored = []
    for order, q in enumerate(QUESTIONS):
        if q["key"] in answered:
            continue
        vals = [attrs.get(pid, {}).get(q["key"], {}).get("value") for pid in pool]
        yes = sum(1 for v in vals if v is True)
        no = sum(1 for v in vals if v is False)
        known = yes + no
        if yes == 0:
            continue  # only show questions supported by some candidate data
        if no > 0:
            p = yes / known
            score = (known / total) * 4 * p * (1 - p)
        else:
            s = yes / total  # yes-or-unknown attribute: a "no" answer can only contradict verified yes
            score = 0.5 * 4 * s * (1 - s)
        scored.append((-score, order, q, yes, no, total - known))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [{"key": q["key"], "text": q["text"].get(lang) or q["text"]["en"], "text_en": q["text"]["en"],
             "candidates_yes": yes, "candidates_no": no, "candidates_unknown": unk, "score": round(-s, 3)}
            for s, _, q, yes, no, unk in scored[:n]]
