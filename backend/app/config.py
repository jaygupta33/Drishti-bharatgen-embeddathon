"""Central configuration. Secrets come only from the server-side .env file."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATA_DIR = Path(os.getenv("PATA_DATA_DIR", str(ROOT / "data")))
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
INDEX_DIR = DATA_DIR / "index"
CACHE_DIR = DATA_DIR / "cache"
DB_PATH = DATA_DIR / "pata.sqlite"
FRONTEND_DIST = ROOT / "frontend" / "dist"

PARAM2_API_BASE_URL = os.getenv("PARAM2_API_BASE_URL", "").rstrip("/")
PARAM2_API_KEY = os.getenv("PARAM2_API_KEY", "")
PARAM2_MODEL_ID = os.getenv("PARAM2_MODEL_ID", "param2-embedding")
# Observed in the live smoke test on 2026-12-16 (2048 floats, L2-normalised).
PARAM2_EXPECTED_DIM = int(os.getenv("PARAM2_EXPECTED_DIM", "2048"))
# Documented Param 2 Embedding query instruction (model card: queries get an instruction, documents none).
# Adopted on DEV splits, confirmed on held-out splits (docs/evidence/param2/instruction_experiment_*.json).
# Set PARAM2_QUERY_INSTRUCTION="" to restore the earlier no-instruction behaviour.
PARAM2_QUERY_INSTRUCTION = os.getenv("PARAM2_QUERY_INSTRUCTION", "Retrieve text based on user query.") or None
PARAM2_BATCH_SIZE = int(os.getenv("PARAM2_BATCH_SIZE", "16"))
PARAM2_TIMEOUT_S = float(os.getenv("PARAM2_TIMEOUT_S", "60"))

CONTACT = os.getenv("PATA_CONTACT", "").strip()
USER_AGENT = "PataHackathonBot/0.1 (BharatGen Embeddathon 2026 research prototype" + (f"; {CONTACT}" if CONTACT else "") + ")"

# Feature switches (pending organizer answers): each can be turned off without code changes if the organizers
# rule that a feature is not allowed. "0"/"false"/"off" disables.
def _flag(name: str, default: bool = True) -> bool:
    return os.getenv(name, "1" if default else "0").strip().lower() not in ("0", "false", "off", "no")


FEATURES = {
    "twin": _flag("PATA_FEATURE_TWIN"),                      # Place Twin + compare: stored document-vector comparison
    "refinement": _flag("PATA_FEATURE_REFINEMENT"),          # Recall clue questions over verified facts
    "location_detection": _flag("PATA_FEATURE_LOCATION_DETECTION"),  # deterministic place-name suggestion
}

MAX_QUERY_CHARS = 1000
# "Not a place description" floor: if the best match over ALL places + towns (every region) scores below this, the
# search shows a no-match message (with a "show anyway" button) instead of results. Measured 17 Dec on 305 real test
# queries (lowest 0.545) vs 30 gibberish and 12 off-topic inputs (docs/evidence/nonsense_floor_results.json).
NONSENSE_FLOOR = float(os.getenv("PATA_NONSENSE_FLOOR", "0.52"))
# Long Memory Search (Recall): Param 2 Embedding's documented and verified input limit is 2048 tokens (query
# instruction included); beyond it the endpoint silently truncates (docs/evidence/context_length_results.json).
# Measured chars/token: en 3.36, hi 3.43, mr 3.53, ta 3.54, romanised Hinglish 2.52 -> 5000 chars stays under the
# limit for every measured script; the API-reported token count is checked as well (never silently truncated).
PARAM2_MAX_INPUT_TOKENS = 2048
MAX_RECALL_CHARS = 5000
MAX_TOP_K = 50

for d in (RAW_DIR, PROCESSED_DIR, INDEX_DIR, CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)
