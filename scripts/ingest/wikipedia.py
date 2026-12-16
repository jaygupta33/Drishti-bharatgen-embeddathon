"""Wikipedia intro enrichment (CC BY-SA 4.0). Only short intros for linked articles."""
from __future__ import annotations

from common import config, fetch_json, read_jsonl, write_jsonl

API = "https://en.wikipedia.org/w/api.php"


def run():
    ents = read_jsonl(config.PROCESSED_DIR / "wikidata_entities.jsonl") + read_jsonl(
        config.PROCESSED_DIR / "wikidata_expand_entities.jsonl")  # coverage expansion (wikidata_expand.py)
    titles = sorted({e["enwiki"] for e in ents if e.get("enwiki")})
    rows = []
    for i in range(0, len(titles), 20):
        batch = titles[i:i + 20]
        try:
            payload, ts = fetch_json("wikipedia", API, params={
                "action": "query", "prop": "extracts|revisions", "rvprop": "ids", "exintro": 1,
                "explaintext": 1, "exlimit": 20, "titles": "|".join(batch), "format": "json",
                "formatversion": 2, "redirects": 1, "maxlag": 5})
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}")
            continue
        norm = {n["to"]: n["from"] for n in payload["query"].get("normalized", [])}
        redir = {r["to"]: r["from"] for r in payload["query"].get("redirects", [])}
        for p in payload["query"]["pages"]:
            if p.get("missing") or not p.get("extract"):
                continue
            t = p["title"]
            orig = redir.get(t, t)
            orig = norm.get(orig, orig)
            rev = (p.get("revisions") or [{}])[0].get("revid")
            rows.append({"title": orig, "resolved_title": t, "extract": p["extract"].strip(),
                         "revid": rev, "retrieved_at": ts,
                         "url": f"https://en.wikipedia.org/w/index.php?title={t.replace(' ', '_')}" + (f"&oldid={rev}" if rev else "")})
        print(f"  wikipedia {min(i + 20, len(titles))}/{len(titles)}", flush=True)
    write_jsonl(config.PROCESSED_DIR / "wikipedia_intros.jsonl", rows)
    print(f"{len(rows)} intros")


if __name__ == "__main__":
    run()
