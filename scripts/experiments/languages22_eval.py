"""22-language evaluation: 10 Mumbai queries per language (8 from eval_queries.py + 2 from probe_queries.json), in English
and all 22 Eighth Schedule languages. Production ranking (Mumbai scope, "Everything" kinds because Marine Drive is filed
as an activity, direct cosine, ID tie-break), compared with the evaluation-only keyword baseline from scripts/evaluate.py
on the same eligible places. Writes evaluation/languages22/eval_results.json. Query text is not logged by the adapter."""
import json, math, sqlite3, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "evaluation/languages22"))
from backend.app import config
from backend.app.services.param2 import Param2Client
from backend.app.services.retrieval import INDEX, Filters
from scripts.evaluate import toks
import eval_queries as EQ

probe = json.loads((ROOT / "evaluation/languages22/probe_queries.json").read_text())["queries"]
INDEX.load()
db = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
names = dict(db.execute("select place_id,name from places"))
texts = dict(db.execute("select place_id,embed_text from places"))
pid = {v: k for k, v in names.items()}
targets = {k: [pid[n]] for k, n in EQ.TARGET_NAMES.items()}
targets["P1"] = [pid["Juhu Beach"], pid["Girgaon Chowpatty"]]
targets["P2"] = [pid["Haji Ali Dargah"]]
mask, _ = INDEX.eligible(Filters(kinds=None, scope="mumbai"))
elig = [int(i) for i in np.nonzero(mask)[0]]
eids = [INDEX.ids[i] for i in elig]
docs = [set(toks(texts[p] or "")) for p in eids]
df = Counter(t for d in docs for t in d); N = len(docs)
idf = {t: math.log((N + 1) / (c + 0.5)) for t, c in df.items()}

def rank(order, tg):
    return min(order.index(t) + 1 for t in tg)

client = Param2Client(db_path=config.DB_PATH)
rows = []
for lang, qs in EQ.Q.items():
    items = [(k, q) for k, q in zip("ABCDEFGH", qs)] + [("P1", probe[lang]["q1"]), ("P2", probe[lang]["q2"])]
    for key, q in items:
        v = client.embed_query(q, purpose="experiment_languages22", instruction=config.PARAM2_QUERY_INSTRUCTION)
        s = INDEX.scores(v)
        order = [INDEX.ids[i] for i in INDEX.rank(s, mask, int(mask.sum()))]
        qt = set(toks(q))
        ks = np.array([sum(idf.get(t, 0) for t in qt & d) for d in docs])
        korder = [eids[i] for i in sorted(range(len(eids)), key=lambda i: (-ks[i], eids[i]))]
        rows.append({"lang": lang, "q": key, "param2": rank(order, targets[key]), "keyword": rank(korder, targets[key]),
                     "top1": names[order[0]], "top3": [names[p] for p in order[:3]], "text": q})
    r = [x for x in rows if x["lang"] == lang]
    print(lang, "P2 hit1", sum(x["param2"] == 1 for x in r), "hit3", sum(x["param2"] <= 3 for x in r),
          "| KW hit1", sum(x["keyword"] == 1 for x in r), flush=True)
conf = {k: v["confidence"] for k, v in probe.items()}; lname = {k: v["name"] for k, v in probe.items()}
summary = {}
for lang in EQ.Q:
    r = [x for x in rows if x["lang"] == lang]
    m = lambda sysk: {"hit@1": round(sum(x[sysk] == 1 for x in r) / len(r), 2), "hit@3": round(sum(x[sysk] <= 3 for x in r) / len(r), 2),
                      "hit@10": round(sum(x[sysk] <= 10 for x in r) / len(r), 2), "mrr": round(sum(1 / x[sysk] for x in r) / len(r), 3)}
    summary[lang] = {"name": lname[lang], "confidence": conf[lang], "n": len(r), "param2": m("param2"), "keyword": m("keyword")}
(ROOT / "evaluation/languages22/eval_results.json").write_text(json.dumps(
    {"eligible": len(eids), "filter": "Mumbai scope, all kinds", "summary": summary, "rows": rows}, ensure_ascii=False, indent=1))
