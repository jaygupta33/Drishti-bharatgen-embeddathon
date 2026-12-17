"""22-language probe: two Mumbai queries per language, production ranking (Mumbai scope, default kinds, direct cosine).
Writes docs/evidence/languages22/results.json. Query text is read from probe_queries.json and is not logged by the adapter."""
import json, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from backend.app import config
from backend.app.services.param2 import Param2Client
from backend.app.services.retrieval import INDEX, Filters

spec = json.loads((ROOT / "evaluation/languages22/probe_queries.json").read_text())
INDEX.load()
db = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
names = dict(db.execute("select place_id,name from places"))
by_name = {v: k for k, v in names.items()}
targets = {"q1": [by_name["Juhu Beach"], by_name["Girgaon Chowpatty"]], "q2": [by_name["Haji Ali Dargah"]]}
mask, _ = INDEX.eligible(Filters(kinds=["place", "destination"], scope="mumbai"))
client = Param2Client(db_path=config.DB_PATH)
rows = []
for code, q in spec["queries"].items():
    for key in ("q1", "q2"):
        v = client.embed_query(q[key], purpose="experiment_languages22", instruction=config.PARAM2_QUERY_INSTRUCTION)
        s = INDEX.scores(v)
        order = INDEX.rank(s, mask, int(mask.sum()))
        ranked = [INDEX.ids[i] for i in order]
        rank = min(ranked.index(t) + 1 for t in targets[key])
        rows.append({"lang": code, "name": q["name"], "confidence": q["confidence"], "query": key, "rank": rank,
                     "top3": [names[p] for p in ranked[:3]]})
        print(code, key, rank, rows[-1]["top3"], flush=True)
out = {"eligible": int(mask.sum()), "targets": {"q1": "Juhu Beach or Girgaon Chowpatty", "q2": "Haji Ali Dargah"}, "rows": rows}
(ROOT / "docs/evidence/languages22/results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
