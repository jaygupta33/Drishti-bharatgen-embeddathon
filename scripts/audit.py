"""Data quality audit: actual counts per source/tier/state, attribute coverage, failed fetches,
merge decisions, and a random sample + all flagged records for manual review."""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.db import connect  # noqa: E402


def main():
    c = connect()
    q = lambda s, *a: c.execute(s, a).fetchall()  # noqa: E731
    rep = {
        "places_total": q("SELECT count(*) FROM places")[0][0],
        "tiers": dict(q("SELECT coverage_tier, count(*) FROM places GROUP BY 1")),
        "by_state": {r[0]: {"all": r[1], "rich": r[2]} for r in q("SELECT state, count(*), sum(coverage_tier='rich') FROM places GROUP BY 1")},
        "category_method": dict(q("SELECT category_method, count(*) FROM places GROUP BY 1")),
        "categories_rich": dict(q("SELECT category, count(*) FROM places WHERE coverage_tier='rich' GROUP BY 1 ORDER BY 2 DESC")),
        "coord_source": dict(q("SELECT coord_source, count(*) FROM places GROUP BY 1")),
        "with_wikidata": q("SELECT count(*) FROM places WHERE wikidata_id IS NOT NULL")[0][0],
        "with_osm_match": q("SELECT count(*) FROM places WHERE osm_id IS NOT NULL")[0][0],
        "with_licensed_image": q("SELECT count(DISTINCT place_id) FROM images")[0][0],
        "with_wikipedia_intro": q("SELECT count(DISTINCT place_id) FROM sources WHERE kind='wikipedia_intro'")[0][0],
        "with_landmarks": q("SELECT count(DISTINCT place_id) FROM landmarks")[0][0],
        "non_english_aliases": q("SELECT count(*) FROM aliases WHERE language NOT IN ('en','und')")[0][0],
        "attribute_values": {f"{r[0]}={'yes' if r[1] == 1 else 'no'}": r[2] for r in q("SELECT key, value, count(*) FROM attributes GROUP BY 1,2")},
        "embed_text_chars": dict(zip(["min", "avg", "max"], q("SELECT min(length(embed_text)), round(avg(length(embed_text))), max(length(embed_text)) FROM places WHERE embed_text IS NOT NULL")[0])),
        "failed_fetches": {p.stem: sum(1 for _ in open(p)) for p in config.RAW_DIR.glob("failed_*.jsonl")},
    }
    mlog = config.PROCESSED_DIR / "merge_log.jsonl"
    if mlog.exists():
        rep["merge_log"] = dict(Counter(json.loads(l)["action"] for l in open(mlog)))
    (config.PROCESSED_DIR / "audit_report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    random.seed(7)
    rich = [r[0] for r in q("SELECT place_id FROM places WHERE coverage_tier='rich'")]
    sample = random.sample(rich, min(20, len(rich)))
    lines = ["# Manual audit sample (random 20 rich records)\n",
             "Check: correct place? coordinates on the map? category right? excerpt really about this place? nearby features plausible?\n"]
    for pid in sample:
        p = q("SELECT * FROM places WHERE place_id=?", pid)[0]
        lms = q("SELECT feature_type, name, distance_m FROM landmarks WHERE place_id=? ORDER BY distance_m LIMIT 5", pid)
        attrs = q("SELECT key, value, method FROM attributes WHERE place_id=?", pid)
        lines += [f"\n## {p['name']} ({pid})", f"- {p['category']} via {p['category_method']} | {p['destination']}, {p['state']}",
                  f"- coords {p['lat']:.5f},{p['lon']:.5f} ({p['coord_source']}) https://www.openstreetmap.org/?mlat={p['lat']}&mlon={p['lon']}",
                  f"- landmarks: {[tuple(x) for x in lms]}", f"- attributes: {[tuple(x) for x in attrs]}",
                  f"- embedded text: {p['embed_text']}", "- verdict: [ ] ok  [ ] problem: ____"]
    (config.PROCESSED_DIR / "audit_sample.md").write_text("\n".join(lines))
    print(f"\nmanual audit sample -> {config.PROCESSED_DIR / 'audit_sample.md'}")


if __name__ == "__main__":
    main()
