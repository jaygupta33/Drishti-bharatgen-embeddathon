"""Can Drishti tell a real place description from gibberish or off-topic text? (measurement for a no-match floor)

Embeds (1) every real test query we have (Mumbai benchmark, 22-language set, probes, meditation set, plus short real
queries people type) and (2) a labelled set of gibberish and off-topic inputs, with Param 2 and the documented query
instruction. For each, records the top-1 cosine over the default Discover filters (Mumbai scope and all regions,
places + towns). No ranking change: this only measures where a "no match" floor could sit.

Usage:  .venv/bin/python scripts/experiments/nonsense_floor_eval.py
Output: docs/evidence/nonsense_floor_results.json   (query text is the test set itself, not user data)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation/languages22"))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import Param2Client  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from backend.app.services.input_check import check_query  # noqa: E402
import eval_queries as EQ  # noqa: E402

L22 = ROOT / "evaluation/languages22"
OUT = ROOT / "docs/evidence/nonsense_floor_results.json"

SHORT_REAL = ["beach", "temple", "Juhu", "fort", "mandir", "dargah", "museum", "a quiet park", "koi dhyan karne ki jagha",
              "samudra kinara", "पुराना किला", "शांत मंदिर", "கடற்கரை", "गणपती मंदिर", "lake with crocodiles",
              "place to watch sunset", "old market", "waterfall near Mumbai", "church", "caves"]

GIBBERISH = ["asdfghjkl", "qwerty uiop", "sdkfj sdkfj lskdjf", "zxcvbnm zxcv", "aaaaaaaaaa", "hhhhhh jjjjj",
             "xyz xyz xyz", "bla bla bla bla", "lorem ipsum dolor sit amet consectetur", "jfkdls ruiewo pqmz",
             "kjhgf poiuy lkjhg", "ठठठठठ", "कखगघ चछजझ टठडढ", "क्ष्त्र ज्ञ्प घ्ढ", "ஙஞண நமய ஙஞண", "ధఫభ ఝఞట",
             "12345 67890", "!!!???...", "abc def ghi jkl", "test test test", "hello", "hi there", "ok",
             "asdf asdf hjkl", "mnbvcxz lkjhgfdsa", "ppppp qqqqq rrrrr", "nnnnnnnnnnnn", "random text here",
             "the the the the", "qwe rty uio pas dfg"]

OFF_TOPIC = ["my laptop is not turning on", "what is the price of bitcoin today", "write a poem about love",
             "how to cook pasta", "मेरा फोन खराब हो गया है", "what is 2 plus 2", "the quick brown fox jumps over the lazy dog",
             "I need a job in software", "who won the cricket match yesterday", "tell me a joke",
             "माझा अभ्यास झाला नाही", "my name is Rahul and I like football"]


def real_queries():
    out = []
    for r in (ROOT / "evaluation/mumbai/benchmark_v1.jsonl").read_text().splitlines():
        if r.strip():
            out.append(("mumbai_benchmark", json.loads(r)["text"]))
    for lang, qs in EQ.Q.items():
        out += [("languages22", q) for q in qs]
    for lang, d in json.loads((L22 / "probe_queries.json").read_text())["queries"].items():
        out += [("probe", d[k]) for k in ("q1", "q2") if d.get(k)]
    for lang, q in json.loads((ROOT / "docs/evidence/languages22" / "meditation_queries.json").read_text())["queries"].items():
        out.append(("meditation", q))
    out += [("short_real", q) for q in SHORT_REAL]
    return out


def main():
    INDEX.load()
    client = Param2Client()
    scopes = {"mumbai": Filters(kinds=["place", "destination"], scope="mumbai"),
              "all": Filters(kinds=["place", "destination"], scope="all")}
    masks = {k: INDEX.eligible(f)[0] for k, f in scopes.items()}
    sets = [("real", s, t) for s, t in real_queries()] + [("gibberish", "gibberish", t) for t in GIBBERISH] + \
           [("off_topic", "off_topic", t) for t in OFF_TOPIC]
    rows = []
    for label, source, text in sets:
        rule = check_query(text)
        v = client.embed_query(text, purpose="experiment_nonsense_floor", instruction=config.PARAM2_QUERY_INSTRUCTION)
        s = INDEX.scores(v)
        rows.append({"label": label, "source": source, "text": text, "rule_rejects": rule is not None,
                     **{f"top1_{k}": round(float(np.max(np.where(m, s, -1))), 4) for k, m in masks.items()}})

    def stats(xs):
        xs = sorted(xs)
        return {"n": len(xs), "min": xs[0], "p05": xs[int(0.05 * (len(xs) - 1))], "median": xs[len(xs) // 2], "max": xs[-1]}

    summary = {}
    for sc in scopes:
        k = f"top1_{sc}"
        summary[sc] = {lab: stats([r[k] for r in rows if r["label"] == lab]) for lab in ("real", "gibberish", "off_topic")}
        # floors: share of each set that would be refused (after the rule check)
        summary[sc]["floors"] = {f"{t:.2f}": {lab: round(sum(1 for r in rows if r["label"] == lab and (r["rule_rejects"] or r[k] < t))
                                                        / sum(1 for r in rows if r["label"] == lab), 3)
                                              for lab in ("real", "gibberish", "off_topic")}
                                 for t in np.arange(0.30, 0.47, 0.01)}
    summary["rule_check"] = {lab: f'{sum(r["rule_rejects"] for r in rows if r["label"] == lab)}/{sum(1 for r in rows if r["label"] == lab)}'
                             for lab in ("real", "gibberish", "off_topic")}
    out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "index_version": INDEX.version,
           "note": "Gibberish and off-topic inputs were written by the team as a labelled test set. Real queries are the "
                   "existing evaluation queries plus short real queries. Measurement only; no ranking change.",
           "summary": summary, "rows": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in summary.items()}, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
