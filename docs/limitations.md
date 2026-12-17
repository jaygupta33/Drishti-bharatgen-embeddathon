# Limitations and design decisions

Measured numbers are in [`evaluation/`](../evaluation/README.md).

## Limitations

| Limitation | What Drishti does about it | What remains |
|---|---|---|
| **Coverage is partial** | 2,179 searchable places in 8 states, 185 in Greater Mumbai, all from open data; a place missing from the data is a clear no-match, never a guess | Most small local places (neighbourhood temples, markets, stalls) have no open description yet. This is the main limit (README section 4) |
| **Small local places are under-described** | One whole-place description per place from Wikivoyage, Wikipedia and Wikidata | Open sources describe famous places in more detail than local ones |
| **Similar places can outrank the target** | Results are shown as *possible candidates* with source text and photo, so users can check | e.g. Gateway of India vs the adjacent Ferry Wharf; Powai Lake vs Tulsi and Vihar lakes |
| **Very short queries tie** | The site suggests adding details when a query is under 5 words or the top scores are within 0.02 | "A place to meditate" alone is ambiguous |
| **Long memories dilute** | Recall accepts up to 5,000 characters, shows a token meter and refuses (never truncates) at the 2,048-token limit | Distinctive details matter more than length |
| **Hinglish and romanised text** | The original text is sent unchanged | Barely measured; no transliteration (not allowed by the competition rules) |
| **Negation and numbers** | Hard constraints are explicit controls (distance, type, region, yes/no answers); free text never becomes a hard filter | "No waterfall nearby" inside the text still influences the embedding |
| **Gibberish detection is approximate** | Rule check + similarity floor 0.52 (0 of 305 real queries refused in testing); a "show anyway" button | Strings of Indian-script letters that are not words (e.g. "कखगघ चछजझ") can still score above the floor |
| **No calibrated "no match" signal** | Results always say "possible candidates" | Needs more labelled queries to calibrate |
| **Distances are straight-line** | Labelled as such, with a directions link | Road distance is a future plan |
| **Evaluation is not independent** | Real numbers with per-language n; web queries leakage-checked | Test queries were written by the team with AI help; no user study yet |
| **Photos** | Only CC0 / public domain / CC BY / CC BY-SA, with author and licence | Many places have no photo |
| **Query text goes to the API** | A privacy note on every page says so; query text is never logged or stored; GPS never sent | The provider's own retention policy is not documented |

## Design decisions

- **Ranking:** confirmed filters → Param 2 embeddings → direct cosine → stable ID tie-break. No keyword fusion or re-ranking.
- **Embedded text:** one standardised whole-place description (about 1,024 tokens), chosen on dev queries and confirmed on
  held-out ones. OpenStreetMap data drives facts, the nearby list and names, but is not embedded (it did not help on dev).
- **Browse-only records:** places with under 160 characters of source text, or positioned only at a town centre without a
  Wikidata identity, are shown but not searchable; short generic listings otherwise crowd out real places.
- **Kind filter:** places + towns by default; activities and neighbourhoods are one click away.
- **Recall pool = 200** candidates; answering questions filters the pool and never re-scores it.
- **Facts are three-state** (yes / no / unknown), from source category or map geometry only, never from similarity.
  Geographic facts are yes-or-unknown, because missing map data is not evidence of absence.
- **Place Twin** uses the stored vector of the reference place, so it makes no model call.
- **Feedback** is stored anonymously and never changes the index.
- **Test places are never added by hand:** places missing from the evaluation sets stay missing, so coverage is not tuned
  to the tests.
