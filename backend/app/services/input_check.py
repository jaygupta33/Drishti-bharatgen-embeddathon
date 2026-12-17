"""Deterministic check for input that cannot be a description of a place (no model involved).

Runs BEFORE Param 2 is called, so obvious junk costs no API call and never shows results. It only refuses inputs that
are clearly not language: keyboard mashing, one character repeated, no letters at all, or one word repeated.
Anything that might be real text (any script, Hinglish, a single place name) is passed through; weak or off-topic
text is then handled by the similarity floor (config.NONSENSE_FLOOR, applied in main.py).
"""
from __future__ import annotations

import re
import unicodedata

_VOWELS = set("aeiouy")
_SPLIT = re.compile(r"[\s.,;:!?()\[\]{}\"'“”‘’।॥|/\\\-–—]+")  # split on spaces/punctuation only, so Indic vowel signs stay inside words


def _letters(text: str) -> list[str]:
    return [c for c in text if c.isalpha() or unicodedata.category(c).startswith("M")]


def _is_latin(tok: str) -> bool:
    return all("a" <= c <= "z" for c in tok)


def _mashed(tok: str) -> bool:
    """A Latin token that no English or romanised Indian word looks like."""
    if len(tok) < 4:
        return False
    if re.search(r"(.)\1{3,}", tok):                  # aaaa, hhhhh
        return True
    if not any(c in _VOWELS for c in tok):            # sdkfj, zxcvbnm
        return True
    return bool(re.search(r"[^aeiouy]{6,}", tok))     # asdfghjkl (strengths has 5)


def check_query(text: str) -> str | None:
    """Return a reason code if the text is clearly not a description, else None."""
    letters = _letters(text)
    if len(letters) < 2:
        return "no_letters"
    if len(letters) >= 3 and len({c.lower() for c in letters}) <= 2:
        return "repeated_characters"
    toks = [t.lower() for t in _SPLIT.split(text) if any(ch.isalpha() for ch in t)]
    if len(toks) >= 2 and len(set(toks)) == 1:
        return "repeated_word"
    latin = [t for t in toks if _is_latin(t)]
    if latin and len(latin) == len(toks):
        mashed = sum(_mashed(t) for t in latin)
        if mashed and mashed * 2 >= len(latin):
            return "keyboard_mash"
    return None


MESSAGE = ("This doesn't look like a description of a place. Try describing what you remember or want: what it looks "
           "like, what people do there, or what is nearby.")
