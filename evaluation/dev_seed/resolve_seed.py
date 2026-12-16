"""Resolve target hints -> place_ids via deterministic name/alias lookup.
Auto-accepts only a single exact (case-folded) name/alias match within the expected state.
Everything else is written to needs_review.json for a human. Out-of-corpus hints are checked for absence."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app.db import connect  # noqa: E402

c = connect()
here = Path(__file__).parent
rows = [json.loads(l) for l in open(here / "queries_seed_unresolved.jsonl")]
M = json.loads((here / "manual_resolutions.json").read_text()) if (here / "manual_resolutions.json").exists() else {}
manual, absent, ooc_ok = M.get("in_corpus", {}), set(M.get("absent", [])), M.get("ooc_confirmed", {})
review, out = [], []
for r in rows:
    hints = [h.strip() for h in r["target_hint"].split("/")]
    cands = {}
    for h in hints:
        for x in c.execute("SELECT DISTINCT p.place_id, p.name, p.state, p.coverage_tier, lower(a.text)=lower(?) AS exact "
                           "FROM aliases a JOIN places p USING(place_id) WHERE lower(a.text) LIKE ? LIMIT 50",
                           (h, f"%{h.lower()}%")):
            cands.setdefault(x["place_id"], dict(x))["exact"] = max(cands.get(x["place_id"], {}).get("exact", 0), x["exact"])
    if r["id"] in absent:
        r["out_of_corpus"], r["ooc_kind"], r["resolution"] = True, "covered_state_not_indexed", "manual_absent"
    if r["out_of_corpus"]:
        in_corpus = [v for v in cands.values() if v["coverage_tier"] == "rich"] if r["id"] not in ooc_ok and r["id"] not in absent else []
        r["ooc_check"] = "absent" if not in_corpus else "PRESENT"
        if in_corpus:
            review.append({"id": r["id"], "hint": r["target_hint"], "problem": "out-of-corpus target found in index", "cands": in_corpus})
            continue
        out.append(r)
        continue
    if r["id"] in manual:
        r["target_place_ids"] = manual[r["id"]]
        r["resolution"] = "manual"
        out.append(r)
        continue
    exact = [v for v in cands.values() if v["exact"] and v["state"] == r["target_state"] and v["coverage_tier"] == "rich"]
    if len(exact) == 1:
        r["target_place_ids"] = [exact[0]["place_id"]]
        r["resolution"] = "auto_exact"
        out.append(r)
    else:
        review.append({"id": r["id"], "hint": r["target_hint"], "state": r["target_state"],
                       "cands": sorted(cands.values(), key=lambda v: (-v["exact"], v["name"]))[:12]})
(here / "needs_review.json").write_text(json.dumps(review, indent=1, ensure_ascii=False))
dst = ROOT / "evaluation" / "private" / "queries.jsonl"
dst.parent.mkdir(parents=True, exist_ok=True)
with open(dst, "w") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"resolved {sum(1 for r in out if not r['out_of_corpus'])} in-corpus, {sum(1 for r in out if r['out_of_corpus'])} out-of-corpus; "
      f"{len(review)} need review -> {here / 'needs_review.json'}")
