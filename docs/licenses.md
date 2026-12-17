# Data and software licenses

| Source | What Drishti stores | License | Obligation and how Drishti meets it |
|---|---|---|---|
| Wikivoyage (en) | Listing text, destination lead/Understand excerpts, coordinates | CC BY-SA 4.0 | Every excerpt links to the exact page revision (`oldid`) with "Wikivoyage contributors". Redistributed derived text stays CC BY-SA. |
| Wikipedia (English and Indian-language editions) | Introduction and section excerpts (capped) | CC BY-SA 4.0 | Revision link + "Wikipedia contributors". |
| Wikidata | QIDs, class, coordinates, multilingual labels/aliases, elevation, image filename | CC0 1.0 | No obligation. Credited anyway. |
| OpenStreetMap | Named nearby features (type, name, osm id) and computed distances | ODbL 1.0 | "© OpenStreetMap contributors" shown on the map and pages. The SQLite file contains a derived database: if distributed, it must be offered under ODbL (see note). |
| Wikimedia Commons | Thumbnail URL, file page, author, license | Per file | Shown only if the license is CC0, PD or CC BY / BY-SA. Author and license shown with the photo. Unknown licenses are rejected. |
| OSM tiles | Map display only | OSMF tile usage policy | Attribution shown. No bulk download. Low-traffic demo only. |

**Note on ODbL:** `data/pata.sqlite` mixes CC BY-SA text with ODbL-derived facts. We do not commit it to the public repo. Anyone can rebuild it with `scripts/run_pipeline.sh`. If we publish it, we will publish it under ODbL with share-alike notice for the text excerpts. *This is our reading of the licenses, not legal advice.*

Software: FastAPI, Pydantic, httpx, NumPy, mwparserfromhell, python-dotenv, uvicorn (Python); React, Vite, TypeScript, Leaflet, react-leaflet (JS). All open source.
