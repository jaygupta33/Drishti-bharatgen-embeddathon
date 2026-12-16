"""Wikimedia Commons image metadata. Keeps only files with an explicitly reusable license."""
from __future__ import annotations

import re
from html import unescape

from common import config, fetch_json, read_jsonl, write_jsonl

API = "https://commons.wikimedia.org/w/api.php"
OK_LICENSE = re.compile(r"^(cc0|cc[- ]by(-sa)?[- ]\d(\.\d)?.*|public domain|pd.*)$", re.I)


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def run():
    ents = read_jsonl(config.PROCESSED_DIR / "wikidata_entities.jsonl") + read_jsonl(
        config.PROCESSED_DIR / "wikidata_expand_entities.jsonl")  # coverage expansion (wikidata_expand.py)
    listings = read_jsonl(config.PROCESSED_DIR / "wv_listings.jsonl")
    files = {e["image"] for e in ents if e.get("image")} | {l["image"] for l in listings if l.get("image")}
    titles = sorted("File:" + f.removeprefix("File:").strip() for f in files if f)
    rows, rejected = [], 0
    for i in range(0, len(titles), 50):
        batch = titles[i:i + 50]
        try:
            payload, ts = fetch_json("commons", API, params={
                "action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata",
                "iiurlwidth": 640, "titles": "|".join(batch), "format": "json",
                "formatversion": 2, "maxlag": 5})
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}")
            continue
        norm = {n["to"]: n["from"] for n in payload["query"].get("normalized", [])}
        for p in payload["query"]["pages"]:
            ii = (p.get("imageinfo") or [None])[0]
            if not ii:
                continue
            md = ii.get("extmetadata", {})
            lic = strip_html(md.get("LicenseShortName", {}).get("value", ""))
            if not OK_LICENSE.match(lic):
                rejected += 1
                continue
            rows.append({"file": norm.get(p["title"], p["title"]).removeprefix("File:"),
                         "file_page": ii.get("descriptionurl"), "thumb_url": ii.get("thumburl"),
                         "author": strip_html(md.get("Artist", {}).get("value", ""))[:200] or "Unknown author (see file page)",
                         "license": lic, "license_url": md.get("LicenseUrl", {}).get("value"),
                         "retrieved_at": ts})
        print(f"  commons {min(i + 50, len(titles))}/{len(titles)}", flush=True)
    write_jsonl(config.PROCESSED_DIR / "commons_images.jsonl", rows)
    print(f"{len(rows)} images with reusable licenses; {rejected} rejected (license unknown/incompatible)")


if __name__ == "__main__":
    run()
