"""Priority 1a: does the competition endpoint accept / ignore / apply the documented query `instruction` field,
and the documented `dimensions` field? Three single requests (no retries). Results -> docs/evidence/param2/endpoint_probe.json"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from backend.app.services.param2 import Param2Client  # noqa: E402

INSTR = "Retrieve text based on user query."
TXT = ["भारत की राजधानी क्या है?", "A quiet beach with a fort nearby where we can watch the sunset"]
c = Param2Client()
plain = c.probe(TXT, "experiment_param2_probe")
instr = c.probe(TXT, "experiment_param2_probe", instruction=INSTR)
dim = c.probe(TXT, "experiment_param2_probe", dimensions=1024)
out = {"created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "endpoint_model": plain.get("model"),
       "texts": TXT, "instruction": INSTR}
for k, r in (("plain", plain), ("instruction", instr), ("dimensions_1024", dim)):
    out[k] = {x: r.get(x) for x in ("status", "latency_ms", "usage", "dims", "norms", "error")}
if plain.get("vectors") and instr.get("vectors"):
    out["cos_plain_vs_instruction"] = [round(float(a @ b), 6) for a, b in zip(plain["vectors"], instr["vectors"])]
    out["instruction_effect"] = ("ignored (identical vectors)" if min(out["cos_plain_vs_instruction"]) > 0.99999
                                 else "applied (vectors differ)")
if plain.get("vectors") and dim.get("vectors"):
    tr = [v[:1024] / np.linalg.norm(v[:1024]) for v in plain["vectors"]]
    out["cos_server1024_vs_prefix_truncation"] = [round(float(a @ b), 6) for a, b in zip(tr, dim["vectors"])]
(ROOT / "docs/evidence/param2/endpoint_probe.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
