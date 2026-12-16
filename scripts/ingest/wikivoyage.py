"""Wikivoyage connector (text CC BY-SA 4.0, attribution: Wikivoyage contributors).

select : choose destination pages in target states, ranked by page length (data availability)
fetch  : fetch wikitext + revision ids for selected pages (batched, cached, resumable)
parse  : extract See/Do listings and destination summaries -> data/processed/*.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict

import mwparserfromhell as mwp

from common import config, fetch_json, read_jsonl, write_jsonl

API = "https://en.wikivoyage.org/w/api.php"
LICENSE = "CC BY-SA 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
DEFAULT_STATES = ["Maharashtra", "Rajasthan", "Kerala", "Himachal Pradesh", "Tamil Nadu",
                  "Goa", "Karnataka", "Uttarakhand"]
KEEP_TYPES = {"see", "do"}
SEL_PATH = config.PROCESSED_DIR / "wv_selected_pages.json"
PAGES_PATH = config.PROCESSED_DIR / "wv_pages.jsonl"


def select(states: list[str], per_state: int):
    idx = json.loads((config.PROCESSED_DIR / "wv_destinations_index.json").read_text())
    cands = [r for r in idx if set(r["states"]) & set(states)]
    titles = sorted({r["title"] for r in cands})
    lengths = {}
    for i in range(0, len(titles), 50):
        payload, _ = fetch_json("wikivoyage_info", API, params={
            "action": "query", "prop": "info", "titles": "|".join(titles[i:i + 50]),
            "format": "json", "formatversion": 2, "redirects": 1})
        redir = {r["from"]: r["to"] for r in payload["query"].get("redirects", [])}
        for p in payload["query"]["pages"]:
            if not p.get("missing"):
                lengths[p["title"]] = p.get("length", 0)
        for f, t in redir.items():
            lengths.setdefault(f, lengths.get(t, 0))
    by_state = defaultdict(list)
    for r in cands:
        st = next(s for s in r["states"] if s in states)
        by_state[st].append((lengths.get(r["title"], 0), r))
    chosen = []
    for st in states:
        ranked = sorted(by_state[st], key=lambda x: -x[0])[:per_state]
        for ln, r in ranked:
            chosen.append({**r, "state": st, "page_length": ln})
        print(f"  {st}: {len(ranked)} pages (of {len(by_state[st])}); lengths {[x[0] for x in ranked[:5]]}...")
    SEL_PATH.write_text(json.dumps(chosen, ensure_ascii=False, indent=1))
    print(f"selected {len(chosen)} pages")


def fetch():
    chosen = json.loads(SEL_PATH.read_text())
    rows = []
    titles = [c["title"] for c in chosen]
    meta = {c["title"]: c for c in chosen}
    for i in range(0, len(titles), 10):
        batch = titles[i:i + 10]
        try:
            payload, ts = fetch_json("wikivoyage_pages", API, params={
                "action": "query", "prop": "revisions", "rvprop": "content|ids|timestamp",
                "rvslots": "main", "titles": "|".join(batch), "format": "json",
                "formatversion": 2, "redirects": 1, "maxlag": 5})
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}")
            continue
        redir = {r["to"]: r["from"] for r in payload["query"].get("redirects", [])}
        for p in payload["query"]["pages"]:
            if p.get("missing") or not p.get("revisions"):
                continue
            rev = p["revisions"][0]
            orig = redir.get(p["title"], p["title"])
            m = meta.get(orig) or meta.get(p["title"]) or {}
            rows.append({"title": p["title"], "pageid": p["pageid"], "revid": rev["revid"],
                         "rev_timestamp": rev["timestamp"], "retrieved_at": ts,
                         "wikitext": rev["slots"]["main"]["content"],
                         "qid": m.get("qid"), "state": m.get("state"),
                         "lat": m.get("lat"), "lon": m.get("lon")})
        print(f"  fetched {min(i + 10, len(titles))}/{len(titles)}", flush=True)
    write_jsonl(PAGES_PATH, rows)
    print(f"{len(rows)} pages saved")


FILE_LINK = re.compile(r"\[\[(?:File|Image):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)


def clean(text: str) -> str:
    if not text:
        return ""
    text = FILE_LINK.sub("", text)
    text = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>", "", text, flags=re.S)
    text = mwp.parse(text).strip_code(normalize=True, collapse=True)
    text = re.sub(r"'{2,}", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _p(t, name):
    if t.has(name):
        return clean(str(t.get(name).value))
    return ""


def _float(s):
    try:
        v = float(s)
        return v
    except (TypeError, ValueError):
        return None


def parse():
    pages = read_jsonl(PAGES_PATH)
    listings, dests = [], []
    for pg in pages:
        code = mwp.parse(pg["wikitext"])
        url = f"https://en.wikivoyage.org/w/index.php?title={pg['title'].replace(' ', '_')}&oldid={pg['revid']}"
        # destination summary: lead + Understand
        sections = code.get_sections(levels=[2], include_lead=True, include_headings=True)
        lead = clean(str(sections[0])) if sections else ""
        understand = ""
        for s in sections[1:]:
            heads = s.filter_headings()
            if heads and heads[0].title.strip_code().strip().lower() == "understand":
                understand = clean(str(s).split("\n", 1)[1] if "\n" in str(s) else "")
                break
        dests.append({"title": pg["title"], "qid": pg["qid"], "state": pg["state"], "lat": pg["lat"],
                      "lon": pg["lon"], "lead": lead, "understand": understand, "url": url,
                      "revid": pg["revid"], "retrieved_at": pg["retrieved_at"], "wikidata": pg["qid"]})
        # listings
        for s in sections[1:]:
            heads = s.filter_headings()
            sec = heads[0].title.strip_code().strip() if heads else ""
            for t in s.filter_templates(recursive=False):
                tname = str(t.name).strip().lower()
                ltype = tname
                if tname in ("listing", "marker"):
                    ltype = _p(t, "type").lower() if tname == "listing" else ""
                if ltype not in KEEP_TYPES:
                    continue
                name = _p(t, "name")
                if not name:
                    continue
                listings.append({
                    "page": pg["title"], "state": pg["state"], "section": sec, "type": ltype,
                    "name": name, "alt": _p(t, "alt"), "content": _p(t, "content") or _p(t, "description"),
                    "address": _p(t, "address"), "directions": _p(t, "directions"),
                    "lat": _float(_p(t, "lat")), "lon": _float(_p(t, "long")),
                    "wikidata": (_p(t, "wikidata") or None), "wikipedia": (_p(t, "wikipedia") or None),
                    "image": (_p(t, "image") or None), "hours": _p(t, "hours"), "price": _p(t, "price"),
                    "lastedit": _p(t, "lastedit"), "url": url, "revid": pg["revid"],
                    "retrieved_at": pg["retrieved_at"],
                })
    write_jsonl(config.PROCESSED_DIR / "wv_listings.jsonl", listings)
    write_jsonl(config.PROCESSED_DIR / "wv_destinations.jsonl", dests)
    with_c = sum(1 for x in listings if x["content"])
    with_ll = sum(1 for x in listings if x["lat"] is not None)
    with_q = sum(1 for x in listings if x["wikidata"])
    print(f"{len(dests)} destinations, {len(listings)} see/do listings "
          f"(content {with_c}, coords {with_ll}, wikidata {with_q})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["select", "fetch", "parse"])
    ap.add_argument("--states", default=",".join(DEFAULT_STATES))
    ap.add_argument("--per-state", type=int, default=15)
    a = ap.parse_args()
    if a.cmd == "select":
        select([s.strip() for s in a.states.split(",")], a.per_state)
    elif a.cmd == "fetch":
        fetch()
    else:
        parse()
