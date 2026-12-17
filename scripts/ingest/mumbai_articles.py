"""Fetch (cached) full English Wikipedia articles for searchable places inside Greater Mumbai, so the frozen
~1024-token description format (scripts/apply_long_descriptions.py) can use them. Usage: mumbai_articles.py <db>"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts" / "ingest"))
from backend.app.services.geo_boundary import in_mumbai  # noqa: E402
from scripts.experiments import description_pilot as dp  # noqa: E402

db = sqlite3.connect(sys.argv[1])
rows = db.execute("SELECT wikipedia_title, lat, lon FROM places WHERE wikipedia_title IS NOT NULL").fetchall()
titles = sorted({t for t, a, b in rows if a is not None and in_mumbai(a, b)})
print(f"{len(titles)} Greater Mumbai articles", flush=True)
for n, t in enumerate(titles, 1):
    try:
        dp.full_article(t)
    except Exception as e:  # bounded: fetch_json already retries; skip and keep short text
        print("  skip", t, type(e).__name__, flush=True)
    if n % 25 == 0:
        print(f"  {n}/{len(titles)}", flush=True)
print("ARTICLES_DONE", flush=True)
