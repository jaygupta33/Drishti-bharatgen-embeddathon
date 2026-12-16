# Limitations, decisions and trade-offs

Status of the 25 Pata v3 limitations in this build. "Done" means the mitigation is implemented in code, **not** that the
limitation is solved. Measured numbers live in `evaluation/results/` and `data/processed/audit_report.json`.

| # | Limitation | What this build does | Status | Remaining caveat |
|---|---|---|---|---|
| 1 | Forgotten-place search is occasional | Discover is the default tab; Place Twin is a separate tab | Done | Demand not validated with users |
| 2 | Small regional coverage | 8 states chosen by Wikivoyage data availability; rich vs basic tiers; actual counts on About page; out-of-corpus → no-match state (after calibration) | Partial | No national rich coverage. Basic tier is small (no broad OSM layer yet) |
| 3 | Famous sites only | Wikivoyage See/Do listings include many smaller places | Partial | Local dhabas, markets and cafes not ingested (P1) |
| 4 | Twin ignores travel factors | Confirmed origin, radius, category and state filters; straight-line distance labelled; directions link; explicit "no cost/crowd/climate claims" note | Done (P0) | No fees, seasons or amenities (P1). No road distance |
| 5 | Long articles favour famous places | One whole-place text per place, fixed field order, per-field caps (listing 600, lead 600, Understand 500, Wikipedia 450/700 chars, ≤5 nearby features) | Done | Caps are engineering choices, not tuned |
| 6 | Regional-language Wikipedia sparse | English corpus + Param 2 cross-lingual retrieval; Wikidata/OSM multilingual names for lookup; UI in EN/HI/MR | Done | Cross-lingual quality per language must be measured |
| 7 | Memories mention feelings | Wikivoyage experiential text is the primary source; nothing is inferred from geometry | Partial | Community descriptions are P2 |
| 8 | Local nicknames missing | Wikidata labels/aliases in 16 languages; OSM `name:*`, `alt_name`, `loc_name`, `old_name` when matched by QID or same name within 200 m | Done | OSM matching is conservative; moderated aliases are P2 |
| 9 | Missing/restricted photos | Commons license check (CC0/PD/CC BY/BY-SA only), author + license shown, neutral placeholder | Done | Many places have no photo |
| 10 | Roman Hindi/Hinglish unknown | Original text is sent unchanged; measured as its own language group in evaluation | Partial | No normalization dictionary yet (P1, only if evaluation shows benefit) |
| 11 | Negation and numbers weak | Strict constraints are explicit controls (radius, type, state, Yes/No clues). Free text is never parsed into hard filters | Partial | No regex extraction or numeric range controls yet (P1) |
| 12 | Similarity-based tags give false yes | Attributes are three-state, from source category or OSM geometry only, each with method + evidence; never from cosine | Done | Category keyword rules can still misclassify (see audit sample) |
| 13 | Wrong memory suppresses true place | Recall searches all indexed regions by default; remembered region is only a view; "sure" can be switched back; non-strict answers never remove anything | Done | — |
| 14 | No-match threshold fragile | No threshold is shown until calibrated on a dev split; frozen threshold reported on test split | Done (mechanism) | Needs enough real in/out-of-corpus queries |
| 15 | One lucky sentence dominates | Ranking uses only the whole-place embedding; excerpts shown separately | Done | — |
| 16 | Team queries echo sources | Evaluation records `origin` and reports by origin; collection guide forbids reading sources | Mechanism done | Depends on real volunteers |
| 17 | Techfest visitor bias | Report actual n and origin; no visitor estimates | Mechanism done | Sample will be small and convenience-based |
| 18 | Small per-language samples | Per-language n always reported next to metrics | Done | Small n is noisy |
| 19 | Refinement simulation only | Simulated refinement clearly labelled; real sessions must be recorded separately | Partial | Real session logging is manual |
| 20 | Manual tagging costly | All tags automatic (category rules + OSM geometry + Wikidata elevation); 20-record audit sample generated | Done | Audit must be read by a human |
| 21 | API stops after deadline | Explicit unavailable state. Browsing, lookup, filters and Place Twin (stored vectors) still work | Partial | New searches cannot work without Param 2. Keeping vectors after the window depends on organizer rules |
| 22 | Ambiguous ranking rules | Safe baseline only (filters → direct cosine); questions drafted in `organizer_questions.md` | Done | Waiting for answers |
| 23 | Source rate limits | Sequential requests, per-host intervals, Retry-After, exponential backoff, raw response cache, failed queue, grid-bounded Overpass | Done | Overpass can still be slow |
| 24 | User memory sent to API | Disclosure must be acknowledged before the first search; query text not logged or persisted; GPS never sent to the model | Done | Provider retention policy unknown |
| 25 | Confirmation poisons index | Feedback stored anonymously (mode, place, verdict) and never written to the index | Done | Moderation pipeline is P2 |

## Decisions
- **Place Twin uses stored document vectors** (no query-mode re-embedding), because the API exposes no separate task mode. If organizers say otherwise, switch to re-embedding the stored text.
- **Question order** uses the spec's coverage-weighted balance formula, which is deterministic and not a model. Questions are only shown when at least one current candidate has a verified "yes".
- **"No" is only asserted from a determined category** (e.g. a fort is "not a place of worship"). Geographic attributes are yes-or-unknown, because missing OSM data is not evidence of absence.
- Ports: the API runs on 8765 because 8000 was already taken on the dev machine.

## Cut or deferred (and why)
- Place DNA multi-aspect, aspect embeddings: P1; needs quota and organizer approval for aggregation.
- Broad 5k–20k basic OSM layer: deferred to protect the P0 critical path.
- Hinglish normalization, negative clues, numeric ranges, saved places, EXIF: P1.

## Dataset and model performance
See the README "Current status" section. All numbers come from real runs. Additional decisions made on real data:
- **Thin-record threshold (160 chars of source text):** short generic listings ("Pine forest", "Island Walk") outranked real targets
  across languages (hubness). On the dev split (n=13), Hit@5 went from 0.46 to 0.77 with no dev target excluded. Caveat: the seed
  targets skew towards famous, well-described places, so this threshold may under-serve small local places (limitation 3).
- **Approximate placement:** 315 listings without coordinates are placed at their destination's centre. This is done only
  when ≥90% of that page's coordinated listings lie within 15 km. They are clearly flagged, have no directions link and get no OSM facts.
- **OSM via Overpass** was unreliable on 16 Dec (both public servers at capacity). Fallback: run multiple slow passes with
  a lighter, cell-clipped query. Geofabrik's full India extract downloaded at <170 KB/s, so it was not viable.
- **Coverage gaps found by the seed set:** Ajanta, Haji Ali, Murud-Janjira, Shaniwar Wada, Sinhagad, Jog Falls, Hampi's Vittala Temple,
  Key Monastery, Fort Aguada, Gommateshwara and Valley of Flowers are not indexed. They are kept as *covered-state, not-indexed* no-match tests
  rather than added by hand, so coverage is not tuned to the test set.
