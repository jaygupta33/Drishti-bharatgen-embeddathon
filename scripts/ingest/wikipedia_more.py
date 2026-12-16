"""More source text for places that already have a Wikidata identity (CC BY-SA 4.0 Wikipedia text, CC0 Wikidata).

Why: memory-style queries describe physical, visible details (a mirror hall, a railway bridge over a waterfall, a
carved lotus ceiling, a ferry ride) and are mostly written in Hindi or Marathi. Our embedded text used only the
English Wikipedia *lead*, which is mostly dates and rulers. This connector adds, systematically for every place
with a Wikidata identity (no evaluation list is consulted):

  sitelinks : hiwiki / mrwiki / tawiki titles from Wikidata         -> data/processed/wd_local_sitelinks.json
  native    : lead section of those native-language articles        -> data/processed/wikipedia_native_intros.jsonl
  sections  : English article sections whose heading names a physical
              description (fixed allow-list below)                  -> data/processed/wikipedia_sections.jsonl

Original-language text only: nothing is translated. Every row keeps title, revision id, URL and retrieval time.
"""
from __future__ import annotations

import json
import re
import sys

from common import config, fetch_json, read_jsonl, write_jsonl
from wikidata import API as WD_API

P = config.PROCESSED_DIR
LOCAL = {"hiwiki": "hi", "mrwiki": "mr", "tawiki": "ta"}
# Section headings (lower-case substring match) that usually describe what a visitor sees. Fixed before evaluation.
SECTION_WORDS = ("architecture", "description", "structure", "layout", "features", "design", "the temple", "the fort",
                 "the palace", "complex", "interior", "exterior", "geography", "geology", "landscape", "topography",
                 "flora", "fauna", "wildlife", "attractions", "tourism", "access", "location", "monuments",
                 "sculpture", "carvings", "paintings", "the falls", "the lake", "the cave", "caves", "temples")
SKIP_WORDS = ("see also", "references", "notes", "external links", "further reading", "bibliography", "gallery")


def _qids():
    ents = read_jsonl(P / "wikidata_entities.jsonl") + read_jsonl(P / "wikidata_expand_entities.jsonl")
    return ents


def sitelinks():
    qids = sorted({e["qid"] for e in _qids()})
    out = {}
    for i in range(0, len(qids), 50):
        try:
            payload, _ = fetch_json("wikidata_api", WD_API, params={
                "action": "wbgetentities", "ids": "|".join(qids[i:i + 50]), "format": "json",
                "props": "sitelinks", "sitefilter": "|".join(LOCAL)})
        except RuntimeError as e:
            print(f"  batch {i} failed: {e}")
            continue
        for qid, ent in payload.get("entities", {}).items():
            sl = {LOCAL[k]: v["title"] for k, v in (ent.get("sitelinks") or {}).items() if k in LOCAL}
            if sl:
                out[qid] = sl
        print(f"  sitelinks {min(i + 50, len(qids))}/{len(qids)}", flush=True)
    (P / "wd_local_sitelinks.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    by = {l: sum(l in v for v in out.values()) for l in LOCAL.values()}
    print(f"{len(out)} QIDs with a native-language article: {by}")


def native():
    sl = json.loads((P / "wd_local_sitelinks.json").read_text())
    rows = []
    for lang in LOCAL.values():
        api = f"https://{lang}.wikipedia.org/w/api.php"
        pairs = sorted((v[lang], q) for q, v in sl.items() if lang in v)
        for i in range(0, len(pairs), 20):
            batch = pairs[i:i + 20]
            title_to_q = {t: q for t, q in batch}
            try:
                payload, ts = fetch_json(f"wikipedia_{lang}", api, params={
                    "action": "query", "prop": "extracts|revisions", "rvprop": "ids", "exintro": 1, "explaintext": 1,
                    "exlimit": 20, "titles": "|".join(t for t, _ in batch), "format": "json", "formatversion": 2,
                    "redirects": 1})
            except RuntimeError as e:
                print(f"  {lang} batch {i} failed: {e}")
                continue
            norm = {n["to"]: n["from"] for n in payload["query"].get("normalized", [])}
            redir = {r["to"]: r["from"] for r in payload["query"].get("redirects", [])}
            for p in payload["query"].get("pages", []):
                ext = (p.get("extract") or "").strip()
                if p.get("missing") or not ext:
                    continue
                t = p["title"]
                orig = norm.get(redir.get(t, t), redir.get(t, t))
                q = title_to_q.get(orig) or title_to_q.get(t)
                if not q:
                    continue
                rev = (p.get("revisions") or [{}])[0].get("revid")
                rows.append({"qid": q, "lang": lang, "title": t, "extract": ext, "revid": rev, "retrieved_at": ts,
                             "url": f"https://{lang}.wikipedia.org/w/index.php?title={t.replace(' ', '_')}"
                                    + (f"&oldid={rev}" if rev else "")})
            print(f"  {lang} {min(i + 20, len(pairs))}/{len(pairs)}", flush=True)
    write_jsonl(P / "wikipedia_native_intros.jsonl", rows)
    print(f"{len(rows)} native-language intros: " + str({l: sum(r['lang'] == l for r in rows) for l in LOCAL.values()}))


_HEAD = re.compile(r"^(={2,4})\s*(.+?)\s*\1\s*$", re.M)


def _split_sections(text: str):
    parts, last, head = [], 0, None
    for m in _HEAD.finditer(text):
        if head is not None:
            parts.append((head, text[last:m.start()].strip()))
        head, last = m.group(2), m.end()
    if head is not None:
        parts.append((head, text[last:].strip()))
    return parts


def sections():
    api = "https://en.wikipedia.org/w/api.php"
    titles = sorted({e["enwiki"] for e in _qids() if e.get("enwiki")})
    rows = []
    for n, t in enumerate(titles, 1):
        try:  # whole-article plain-text extracts are limited to one page per request by the API
            payload, ts = fetch_json("wikipedia", api, params={
                "action": "query", "prop": "extracts|revisions", "rvprop": "ids", "explaintext": 1,
                "exsectionformat": "wiki", "titles": t, "format": "json", "formatversion": 2, "redirects": 1})
        except RuntimeError as e:
            print(f"  {t}: {e}")
            continue
        for p in payload["query"].get("pages", []):
            ext = p.get("extract") or ""
            keep = []
            for head, body in _split_sections(ext):
                h = head.lower()
                if any(w in h for w in SKIP_WORDS) or not body:
                    continue
                if any(w in h for w in SECTION_WORDS):
                    keep.append({"heading": head, "text": body})
            if keep:
                rev = (p.get("revisions") or [{}])[0].get("revid")
                rows.append({"title": t, "resolved_title": p["title"], "sections": keep, "revid": rev, "retrieved_at": ts,
                             "url": f"https://en.wikipedia.org/w/index.php?title={p['title'].replace(' ', '_')}"
                                    + (f"&oldid={rev}" if rev else "")})
        if n % 50 == 0:
            print(f"  sections {n}/{len(titles)} ({len(rows)} with descriptive sections)", flush=True)
            write_jsonl(P / "wikipedia_sections.jsonl", rows)  # incremental
    write_jsonl(P / "wikipedia_sections.jsonl", rows)
    print(f"{len(rows)} of {len(titles)} articles have descriptive sections")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("sitelinks", "all"):
        sitelinks()
    if cmd in ("native", "all"):
        native()
    if cmd in ("sections", "all"):
        sections()
