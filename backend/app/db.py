"""SQLite storage for place metadata, provenance, evidence and the model-call audit log."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS places (
  place_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  category TEXT,
  category_method TEXT,
  listing_type TEXT,
  state TEXT,
  destination TEXT,
  lat REAL, lon REAL,
  coord_source TEXT,
  wikidata_id TEXT,
  osm_id TEXT,
  wikivoyage_page TEXT,
  wikipedia_title TEXT,
  elevation_m REAL,
  coverage_tier TEXT NOT NULL DEFAULT 'basic',
  embed_text TEXT,
  embed_text_hash TEXT,
  data_completeness REAL,
  updated_at TEXT,
  record_kind TEXT,
  eligibility_note TEXT
);
CREATE INDEX IF NOT EXISTS idx_places_qid ON places(wikidata_id);
CREATE INDEX IF NOT EXISTS idx_places_state ON places(state);
CREATE TABLE IF NOT EXISTS aliases (
  place_id TEXT, text TEXT, language TEXT, kind TEXT, source_id TEXT,
  UNIQUE(place_id, text, language)
);
CREATE INDEX IF NOT EXISTS idx_alias_text ON aliases(text);
CREATE TABLE IF NOT EXISTS sources (
  source_id TEXT PRIMARY KEY,
  place_id TEXT, kind TEXT, url TEXT, title TEXT, section TEXT,
  license TEXT, attribution TEXT, revision TEXT, retrieved_at TEXT, excerpt TEXT
);
CREATE INDEX IF NOT EXISTS idx_sources_place ON sources(place_id);
CREATE TABLE IF NOT EXISTS attributes (
  place_id TEXT, key TEXT, value INTEGER, method TEXT, evidence TEXT,
  PRIMARY KEY(place_id, key)
);
CREATE TABLE IF NOT EXISTS landmarks (
  place_id TEXT, feature_type TEXT, name TEXT, osm_ref TEXT,
  distance_m REAL, method TEXT
);
CREATE INDEX IF NOT EXISTS idx_landmarks_place ON landmarks(place_id);
CREATE TABLE IF NOT EXISTS images (
  place_id TEXT, file_page TEXT, thumb_url TEXT, author TEXT,
  license TEXT, license_url TEXT, source TEXT
);
CREATE TABLE IF NOT EXISTS model_calls (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT, purpose TEXT, text_count INTEGER, prompt_tokens INTEGER,
  latency_ms REAL, status TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT, mode TEXT, place_id TEXT, verdict TEXT
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(places)")}
    for col in ("record_kind", "eligibility_note"):  # additive migration for databases built before 2026-12-16 22:00 IST
        if col not in cols:
            conn.execute(f"ALTER TABLE places ADD COLUMN {col} TEXT")
    return conn


@contextmanager
def session(path: Path | str = DB_PATH):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
