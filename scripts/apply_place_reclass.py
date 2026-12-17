"""Apply the 17 Dec place-reclassification rule to the existing database without a full rebuild (no model calls).

Same rule as scripts/build_places.py: a record of kind "activity" becomes "place" if its name is a venue (taxonomy
_VENUE_NAME: promenade, racecourse, cinema, theatre, ...) or its Wikidata class is a physical place (PLACE_CLASSES).
Only record_kind changes; the embedded text and the index are untouched. Prints the place_ids it changed.
Usage: .venv/bin/python scripts/apply_place_reclass.py [--dry-run]
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.taxonomy import _VENUE_NAME  # noqa: E402
from scripts.build_places import PLACE_CLASSES  # noqa: E402

labels = json.loads((config.PROCESSED_DIR / "wikidata_class_labels.json").read_text())
p31 = {}
for f in ("wikidata_entities.jsonl", "wikidata_expand_entities.jsonl"):
    for line in (config.PROCESSED_DIR / f).read_text().splitlines():
        d = json.loads(line)
        p31[d["qid"]] = d.get("p31", [])

db = sqlite3.connect(config.DB_PATH)
changed = []
for pid, name, qid in db.execute("SELECT place_id, name, wikidata_id FROM places WHERE record_kind='activity'").fetchall():
    if _VENUE_NAME.search(name or "") or any(labels.get(c, "") in PLACE_CLASSES for c in p31.get(qid or "", [])):
        changed.append((pid, name))
if "--dry-run" not in sys.argv:
    db.executemany("UPDATE places SET record_kind='place' WHERE place_id=?", [(p,) for p, _ in changed])
    db.commit()
print(json.dumps(changed, ensure_ascii=False))
print(len(changed), "records ->", "place" if "--dry-run" not in sys.argv else "(dry run)")
