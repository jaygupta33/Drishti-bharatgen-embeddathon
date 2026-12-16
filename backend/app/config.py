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
PARAM2_BATCH_SIZE = int(os.getenv("PARAM2_BATCH_SIZE", "16"))
PARAM2_TIMEOUT_S = float(os.getenv("PARAM2_TIMEOUT_S", "60"))

CONTACT = os.getenv("PATA_CONTACT", "").strip()
USER_AGENT = "PataHackathonBot/0.1 (BharatGen Embeddathon 2026 research prototype" + (f"; {CONTACT}" if CONTACT else "") + ")"

MAX_QUERY_CHARS = 1000
MAX_TOP_K = 50

for d in (RAW_DIR, PROCESSED_DIR, INDEX_DIR, CACHE_DIR):
    d.mkdir(parents=True, exist_ok=True)
