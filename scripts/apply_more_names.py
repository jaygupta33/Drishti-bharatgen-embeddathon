"""Add the extra Wikidata names (data/processed/wikidata_more_names.jsonl) to the aliases table, for name lookup.
Idempotent (INSERT OR IGNORE). Does not touch places.embed_text, so the semantic index stays valid.
Note: if scripts/apply_long_descriptions.py is re-run later, its "Also known as" list may pick some of these names."""
import json, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
db = sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data/pata.sqlite")
by_qid = {}
for pid, q in db.execute("select place_id, wikidata_id from places where wikidata_id like 'Q%'"):
    by_qid.setdefault(q, []).append(pid)
rows = set()
for line in open(ROOT / "data/processed/wikidata_more_names.jsonl"):
    e = json.loads(line)
    for pid in by_qid.get(e["qid"], []):
        for lang, lab in e["labels"].items():
            rows.add((pid, lab, lang.split("-")[0], "wikidata_label", f"{pid}:wikidata"))
        for lang, al in e["aliases"].items():
            for a in al:
                rows.add((pid, a, lang.split("-")[0], "wikidata_alias", f"{pid}:wikidata"))
before = db.execute("select count(*) from aliases").fetchone()[0]
db.executemany("INSERT OR IGNORE INTO aliases VALUES (?,?,?,?,?)", sorted(rows)); db.commit()
print("aliases added:", db.execute("select count(*) from aliases").fetchone()[0] - before)
