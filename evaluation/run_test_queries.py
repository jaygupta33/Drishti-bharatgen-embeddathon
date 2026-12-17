"""Run Drishti's Mumbai test queries exactly as the website does and record what it returned.

For each of the 32 queries in evaluation/mumbai/benchmark_v1.jsonl (English, Hindi, Marathi, Hinglish):
  - Drishti: Param 2 query embedding (documented instruction) → website default filters (Mumbai scope, places + towns)
    → direct cosine → stable ID tie-break. Records the top 3 places and the rank of the correct place.
  - Keyword search (baseline, evaluation only): TF-IDF word overlap between the query and each place's text, same places.
    A place that shares no word with the query is "not found".
Writes evaluation/test_queries_results.json and prints the summary. One Param 2 call per query.

Usage: .venv/bin/python evaluation/run_test_queries.py
"""
from __future__ import annotations

import json
import math
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import config  # noqa: E402
from backend.app.services.param2 import Param2Client  # noqa: E402
from backend.app.services.retrieval import INDEX, Filters  # noqa: E402
from scripts.evaluate import toks  # noqa: E402

OUT = ROOT / "evaluation/test_queries_results.json"

# English meaning of each non-English query (written by the team; the English queries are their own meaning)
MEANING = {
    "mum_002": "A dargah in the middle of the sea, reached on foot by a thin path that goes under water when the tide comes in",
    "mum_003": "An old holy tank with steps at the foot of a hill near the sea, small temples and ducks around it",
    "mum_005": "Old caves on a hill inside a jungle, with rooms where Buddhist monks lived and a big hall with a stupa",
    "mum_007": "An old Hindu cave under the ground in the middle of the city, Shiva and goddess statues inside, houses and roads above",
    "mum_009": "A very big, old Gothic-style railway station that is a World Heritage Site",
    "mum_010": "A tall clock tower on a university campus, a Gothic-style stone building",
    "mum_012": "A place in the city to eat bhel puri on the beach and watch the sunset in the evening",
    "mum_013": "An old Portuguese fort on rocks by the sea, from where you can see a long bridge built over the sea",
    "mum_016": "An old Shiva temple on a hill in South Mumbai that you reach by climbing steps",
    "mum_018": "A big forested national park inside the city that also has old Buddhist caves",
    "mum_020": "As a child we went to a park on a hill with a very big shoe built for children to play in",
    "mum_022": "The oldest museum in the city, a Victorian building, inside the zoo garden",
    "mum_024": "A huge golden pagoda-like domed building, a meditation centre, by the sea in the north of the city",
    "mum_026": "Ruins of an old fort by the sea from where a long bridge is visible, a place for sunsets",
    "mum_027": "An old Shiva temple on a hill near the sea, with the story that Lord Rama made a lingam of sand",
    "mum_029": "An old big market in a carved stone British building where fruit, vegetables and birds are sold",
    "mum_031": "An old goddess temple linked to the city's name, in a crowded market area",
    "mum_032": "An old mansion that is now a museum, where Gandhi stayed when he came to Mumbai",
}


def main():
    INDEX.load()
    db = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    names = dict(db.execute("SELECT place_id, name FROM places"))
    texts = dict(db.execute("SELECT place_id, embed_text FROM places"))
    by_qid = {q: p for p, q in db.execute("SELECT place_id, wikidata_id FROM places WHERE wikidata_id IS NOT NULL")}
    mask, _ = INDEX.eligible(Filters(kinds=["place", "destination"], scope="mumbai"))   # website defaults
    elig = [int(i) for i in np.nonzero(mask)[0]]
    eids = [INDEX.ids[i] for i in elig]
    docs = [set(toks(texts[p] or "")) for p in eids]
    df = Counter(t for d in docs for t in d)
    idf = {t: math.log((len(docs) + 1) / (c + 0.5)) for t, c in df.items()}
    client = Param2Client(db_path=config.DB_PATH)

    rows = []
    for line in (ROOT / "evaluation/mumbai/benchmark_v1.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        q = json.loads(line)
        targets = {by_qid[t] for t in q["target_qids"] if t in by_qid}
        v = client.embed_query(q["text"], purpose="evaluation_query_mumbai", instruction=config.PARAM2_QUERY_INSTRUCTION)
        order = [INDEX.ids[i] for i in INDEX.rank(INDEX.scores(v), mask, len(elig))]
        p_rank = next((k + 1 for k, p in enumerate(order) if p in targets), None)
        qt = set(toks(q["text"]))
        ks = [sum(idf.get(t, 0) for t in qt & d) for d in docs]
        korder = [eids[i] for i in sorted(range(len(eids)), key=lambda i: (-ks[i], eids[i])) if ks[i] > 0]
        k_rank = next((k + 1 for k, p in enumerate(korder) if p in targets), None)
        rows.append({"id": q["id"], "language": q["language"], "mode": q["mode"], "query": q["text"],
                     "english_meaning": MEANING.get(q["id"], q["text"]),
                     "correct": [names[t] for t in sorted(targets)], "drishti_top3": [names[p] for p in order[:3]],
                     "drishti_rank": p_rank, "keyword_top1": names[korder[0]] if korder else None, "keyword_rank": k_rank})

    def metrics(key, rs):
        r = [x[key] for x in rs]
        return {"n": len(r), **{f"hit@{k}": round(sum(1 for x in r if x and x <= k) / len(r), 3) for k in (1, 3, 5, 10)},
                "mrr": round(sum(1 / x for x in r if x) / len(r), 3)}

    summary = {"all": {"drishti": metrics("drishti_rank", rows), "keyword": metrics("keyword_rank", rows)}}
    for lang in ("en", "hi", "mr", "hinglish"):
        rs = [x for x in rows if x["language"] == lang]
        summary[lang] = {"drishti": metrics("drishti_rank", rs), "keyword": metrics("keyword_rank", rs)}
    OUT.write_text(json.dumps({"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "index_version": INDEX.version, "eligible_places": len(elig),
                               "settings": "Mumbai scope, places + towns (website defaults)", "summary": summary,
                               "rows": rows}, ensure_ascii=False, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
