"""Fetch Wikidata labels and aliases (CC0) for the Eighth Schedule languages the first fetch did not request
(Bodo, Dogri, Kashmiri, Goan Konkani, Maithili, Manipuri, Santali, Sindhi; plus script variants), for every place
with a Wikidata ID. Output: data/processed/wikidata_more_names.jsonl. Apply with scripts/apply_more_names.py.
Names are used for name lookup only; they are not added to the embedded text (the index is unchanged)."""
from __future__ import annotations
import sqlite3, sys
from pathlib import Path
from common import config, fetch_json, write_jsonl

API = "https://www.wikidata.org/w/api.php"
LANGS = ["brx", "doi", "ks", "ks-arab", "ks-deva", "gom", "gom-deva", "gom-latn", "mai", "mni", "sat", "sd"]

def main():
    root = Path(__file__).resolve().parents[2]
    db = sqlite3.connect(f"file:{root / 'data/pata.sqlite'}?mode=ro", uri=True)
    qids = sorted({q for (q,) in db.execute("select wikidata_id from places where wikidata_id like 'Q%'")})
    rows = []
    for i in range(0, len(qids), 50):
        batch = qids[i:i + 50]
        try:
            payload, ts = fetch_json("wikidata_api", API, params={
                "action": "wbgetentities", "ids": "|".join(batch), "format": "json",
                "props": "labels|aliases", "languages": "|".join(LANGS)})
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}"); continue
        for qid, ent in payload.get("entities", {}).items():
            labels = {k: v["value"] for k, v in ent.get("labels", {}).items()}
            aliases = {k: [a["value"] for a in v] for k, v in ent.get("aliases", {}).items()}
            if labels or aliases:
                rows.append({"qid": qid, "labels": labels, "aliases": aliases, "retrieved_at": ts})
        print(f"  {min(i + 50, len(qids))}/{len(qids)}", flush=True)
    write_jsonl(root / "data/processed/wikidata_more_names.jsonl", rows)
    print("entities with names:", len(rows))

if __name__ == "__main__":
    main()
