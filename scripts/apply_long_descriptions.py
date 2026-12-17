"""Write the frozen L1024 place descriptions into a CANDIDATE database copy (never the live DB by default).

Decision: docs/evidence/description_decision_frozen.json (dev pilot), confirmed on the held-out pilot
(docs/evidence/description_length_ablation_heldout.json). The text is exactly the pilot's construction
(scripts/experiments/description_pilot.py: ordered_material + cut at 1024 tokens): verified source material in a fixed
order, cut at a sentence boundary, nothing invented or padded. The previous (B) text is kept in ablation_texts as
'B_short' for rollback, and a 'wikipedia_article' source row records the article revision used (CC BY-SA 4.0).

  .venv/bin/python scripts/apply_long_descriptions.py --db data/l1024_env/pata.sqlite [--cache-only] [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "ingest"))
import common  # noqa: E402
from scripts.experiments import description_pilot as dp  # noqa: E402

CAP = 1024


def main(a):
    db_path = Path(a.db).resolve()
    if db_path == (ROOT / "data" / "pata.sqlite").resolve() and not a.allow_live:
        raise SystemExit("refusing to modify the live database; use a candidate copy (or --allow-live at activation)")
    if a.cache_only:
        orig = common.fetch_json
        common.fetch_json = lambda *x, **k: orig(*x, **{**k, "cache_only": True})
    db = sqlite3.connect(db_path)
    rows = db.execute("SELECT place_id, embed_text, wikipedia_title FROM places WHERE coverage_tier='rich' "
                      "AND embed_text IS NOT NULL ORDER BY place_id").fetchall()
    changed, missing, tok = 0, 0, 0
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for n, (pid, old, title) in enumerate(rows, 1):
        try:
            _, parts = dp.ordered_material(db, pid)
        except RuntimeError:  # article not cached in --cache-only mode
            missing += 1
            continue
        text = dp.cut(parts, CAP) or old
        tok += len(text) / dp.CPT
        if text == old:
            continue
        changed += 1
        if not a.dry_run:
            db.execute("INSERT OR REPLACE INTO ablation_texts (place_id, variant, text) VALUES (?,?,?)", (pid, "B_short", old))
            db.execute("UPDATE places SET embed_text=?, embed_text_hash=? WHERE place_id=?",
                       (text, hashlib.sha256(text.encode()).hexdigest(), pid))
            if title:
                db.execute("INSERT OR REPLACE INTO sources (source_id, place_id, kind, url, title, section, license, "
                           "attribution, revision, retrieved_at, excerpt) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                           (f"{pid}:wikipedia_article", pid, "wikipedia_article",
                            "https://en.wikipedia.org/wiki/" + title.replace(" ", "_"), title,
                            "article text used in the embedded description (up to ~1024 tokens)", "CC BY-SA 4.0",
                            "Wikipedia contributors", None, now, None))
        if n % 200 == 0:
            print(f"  {n}/{len(rows)}", flush=True)
    if not a.dry_run:
        db.commit()
    print(f"rich={len(rows)} changed={changed} missing_article_cache={missing} est_tokens_all={int(tok)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--cache-only", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-live", action="store_true")
    main(ap.parse_args())
