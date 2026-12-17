"""Categorise every failed web-sourced Recall query (target not in the top 5) for one index version.

Categories (from the task): missing_destination, browse_only_destination, insufficient_source_description,
generic_record_dominating, language_understanding_failure, incorrect_or_ambiguous_ground_truth
(+ out_of_coverage, which is not a failure of the index).

- missing / browse-only / out-of-coverage are decided by rule from the record's index status.
- For searchable targets the primary category is a MANUAL judgement (assistant, provisional), made by reading the
  query against the target's embedded text and the retrieved top 10. It is stored in MANUAL below with a reason.
- generic_record_dominating is also measured: the share of the top 10 taken by "hub" records, i.e. records that
  appear in the top 10 of at least 25% of all web queries in the same run.
The analysis reads all splits. It is used to choose which CLASS of source-wide data fix to try; every fix is then
accepted or rejected on dev metrics only, and no query text or target-specific content is added to the index.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MANUAL = {  # query_id: (primary, secondary or None, reason)
    "web_re_003": ("insufficient_source_description", "generic_record_dominating",
                   "Target text is history/statistics; it never mentions the ferry across the creek, the golden spire or the lion gate."),
    "web_re_004": ("insufficient_source_description", None,
                   "Query describes the pool, life jackets and the railway passing above; the lead gives height and legend only. The query never says 'waterfall'."),
    "web_re_006": ("incorrect_or_ambiguous_ground_truth", "generic_record_dominating",
                   "Parasailing/jet-ski/banana ride on a beach fits many Goa beaches; the community answer names one town."),
    "web_re_007": ("insufficient_source_description", None,
                   "Top results are Rajasthan palaces (semantics understood); the mirror-studded hall is not in the target text."),
    "web_re_008": ("generic_record_dominating", "language_understanding_failure",
                   "Target text does describe a palace in the middle of a lake, yet unrelated generic listings fill the top 5."),
    "web_re_009": ("incorrect_or_ambiguous_ground_truth", "language_understanding_failure",
                   "Fountains + lotus pond + garden also describe several indexed gardens (e.g. Brindavan Gardens), which rank above the target."),
    "web_re_010": ("language_understanding_failure", None,
                   "Target text mentions coloured glass and Lake Pichola; palaces rank first but the fine detail (blue glass courtyard) is not matched (rank > 20)."),
    "web_re_021": ("incorrect_or_ambiguous_ground_truth", None,
                   "A jeep ride into a quiet forest with no tiger sighting fits any tiger reserve; top 1 is another national park."),
    "web_re_022": ("incorrect_or_ambiguous_ground_truth", None,
                   "A boat on a lake ringed by hills fits Kodai Lake and others; the target ranks around 20."),
    "web_re_026": ("browse_only_destination", None,
                   "The specific waterfall is not searchable; only its town matches (container-only acceptance)."),
    "web_re_030": ("insufficient_source_description", None,
                   "Target text has no magazine cellar or tidal water; results are other coastal forts."),
    "web_re_034": ("insufficient_source_description", "generic_record_dominating",
                   "Target text is 236 characters and does not mention the carved lotus ceiling; a generic meditation hall ranks first."),
}


def main(per_query_path: str):
    per = json.load(open(per_query_path))
    recs = {json.loads(l)["query_id"]: json.loads(l) for l in open(ROOT / "evaluation/web_sourced/queries_web_v1.jsonl")}
    top10_count = Counter()
    for p in per:
        for x in p.get("top10_param2", p.get("top5_param2", [])):
            top10_count[x[0]] += 1
    hubs = {pid for pid, n in top10_count.items() if n >= 0.25 * len(per)}
    rows = []
    for p in per:
        if p["mode"] != "recall":
            continue
        if p.get("rank_param2") and p["rank_param2"] <= 5:
            continue
        r = recs[p["id"]]
        st = r.get("expected_index_status", "")
        if p["id"] in MANUAL and p["targets"]:
            prim, sec, why = MANUAL[p["id"]]
        elif st.startswith("out_of_coverage"):
            prim, sec, why = "out_of_coverage", None, "Target is outside the 8 covered states."
        elif st.startswith("browse_only") or (st.startswith("searchable_container_only") and not p["targets"]):
            prim, sec, why = "browse_only_destination", None, "Target exists in the dataset but is not searchable (eligibility rules)."
        elif not p["targets"]:
            prim, sec, why = "missing_destination", None, "Target place is not in the dataset."
        else:
            prim, sec, why = "unreviewed", None, "Searchable target failed in this run but has no manual review yet."
        top = p.get("top10_param2", p.get("top5_param2", []))
        rows.append({"query_id": p["id"], "split": p["split"], "language": p["language"], "index_status": st,
                     "rank": p.get("rank_param2"), "primary": prim, "secondary": sec, "reason": why,
                     "hub_share_of_top": round(sum(x[0] in hubs for x in top) / max(1, len(top)), 2)})
    out = {"per_query_file": Path(per_query_path).name, "hub_records": sorted(hubs),
           "hub_definition": "in the top list of >= 25% of web queries in this run",
           "counts_primary": dict(Counter(r["primary"] for r in rows)),
           "counts_by_split": {sp: dict(Counter(r["primary"] for r in rows if r["split"] == sp))
                               for sp in sorted({r["split"] for r in rows})},
           "queries_with_hub_in_top": sum(r["hub_share_of_top"] > 0 for r in rows), "failed_recall": len(rows),
           "note": "Manual categories are provisional assistant judgements; see MANUAL in failure_analysis.py for reasons.",
           "rows": rows}
    return out


if __name__ == "__main__":
    res = main(sys.argv[1])
    dest = ROOT / "docs/evidence/web_sourced" / (sys.argv[2] if len(sys.argv) > 2 else "failure_analysis_v1.json")
    dest.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, ensure_ascii=False))
