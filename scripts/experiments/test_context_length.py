"""Priority 2: verify the context limit of the competition endpoint (documented maximum input: 2048 tokens).

The official tokenizer is gated on Hugging Face (licence acceptance required), so token counts here are the API's
own `usage.prompt_tokens` (per single-text request); character targets are estimated from a calibration request.

Method: for each target length L, two documents are built from the SAME prefix of real, verified place descriptions
(Drishti's own embedded texts: Wikivoyage/Wikipedia, licensed) and differ ONLY in a final clue sentence:
  doc_island : prefix + "This small temple stands on a rocky island and is reached only by a ferry boat."
  doc_steps  : prefix + "This small temple stands on a bare hilltop and is reached by about five hundred rock-cut steps."
and one query (with the production query instruction) "a temple on an island that we reached by ferry boat".
If cos(doc_island, doc_steps) == 1.0 the end of the text was not seen (truncated). If the query prefers doc_island,
the final clue still influences the embedding at that length. Processing success is NOT taken as understanding.

At most ONE request above the documented limit is sent (to observe reject vs. silent truncation).
Results -> docs/evidence/context_length_results.json. Every call is logged (purpose experiment_context_length).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import Param2Client  # noqa: E402

CLUE_A = "This small temple stands on a rocky island and is reached only by a ferry boat."
CLUE_B = "This small temple stands on a bare hilltop and is reached by about five hundred rock-cut steps."
QUERY = "a temple on an island that we reached by ferry boat"
TARGETS = (128, 512, 1024, 1800, 2000, 2300)  # 2300 = the single over-limit probe


def filler_text(n_chars: int) -> str:
    db = sqlite3.connect(ROOT / "data" / "pata.sqlite")
    texts = [r[0] for r in db.execute("SELECT embed_text FROM places WHERE coverage_tier='rich' AND category IN "
                                      "('museum','market','park') ORDER BY place_id")]  # neutral topics, no islands/steps
    out = ""
    for t in texts:
        if "island" in t.lower() or "steps" in t.lower() or "ferry" in t.lower():
            continue
        out += t + " "
        if len(out) >= n_chars:
            break
    return out[:n_chars].rsplit(" ", 1)[0] + "."


def main():
    c = Param2Client(db_path=ROOT / "data" / "pata.sqlite")
    P = "experiment_context_length"
    calib_text = filler_text(4000)
    cal = c.probe([calib_text], P)
    cpt = len(calib_text) / cal["usage"]["prompt_tokens"]
    qv = c.probe([QUERY], P, instruction=config.PARAM2_QUERY_INSTRUCTION)["vectors"][0]
    rows = []
    for L in TARGETS:
        clue_tokens = len(CLUE_B) / cpt
        prefix = filler_text(max(0, int((L - clue_tokens) * cpt)))
        da, db_ = prefix + " " + CLUE_A, prefix + " " + CLUE_B
        ra = c.probe([da], P)
        if ra.get("status") != 200:
            rows.append({"target_tokens": L, "chars": len(da), "status": ra.get("status"), "error": ra.get("error"),
                         "latency_ms": ra.get("latency_ms")})
            break  # do not repeat invalid requests
        rb = c.probe([db_], P)
        va, vb = ra["vectors"][0], rb["vectors"][0]
        rows.append({
            "target_tokens": L, "chars": len(da), "estimated_tokens": round(len(da) / cpt),
            "reported_prompt_tokens": ra["usage"]["prompt_tokens"], "status": ra["status"],
            "dims": ra["dims"][0], "norm": ra["norms"][0], "latency_ms": ra["latency_ms"],
            "cos_island_vs_steps": round(float(va @ vb), 6),
            "query_score_island": round(float(qv @ va), 4), "query_score_steps": round(float(qv @ vb), 4),
            "clue_effective": bool(qv @ va > qv @ vb),
            "suspected_truncation": bool(float(va @ vb) > 0.99999),
        })
        print(rows[-1], flush=True)
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": config.PARAM2_MODEL_ID,
           "documented_max_tokens": 2048, "tokenizer": "official tokenizer gated on Hugging Face; counts are API-reported",
           "chars_per_token_calibration": round(cpt, 3), "query": QUERY, "query_instruction": config.PARAM2_QUERY_INSTRUCTION,
           "clue_a": CLUE_A, "clue_b": CLUE_B, "rows": rows,
           "note": "Documents are real place descriptions from Drishti's index plus one synthetic clue sentence; this is a "
                   "diagnostic of the endpoint, not an evaluation of user queries."}
    (ROOT / "docs/evidence" / "context_length_results.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
