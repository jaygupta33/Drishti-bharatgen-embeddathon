# Evidence files

Raw results behind specific statements in the documentation and code. The evaluation results themselves (test queries,
what Drishti returned, scores, keyword comparison) are in [`evaluation/`](../../evaluation/README.md).

| File | Supports |
|---|---|
| `nonsense_floor_results.json` | The 0.52 "doesn't look like a place description" floor (`backend/app/config.py`) |
| `context_length_results.json` | Param 2's 2,048-token input limit and truncation behaviour |
| `param2/endpoint_probe.json`, `param2/instruction_experiment_{dev,heldout}.json` | The documented API fields and the query instruction choice |
| `description_length_ablation*.json`, `description_decision_frozen.json` | The place-description length choice |
| `dimension_ablation.json` | Why full 2,048-dimension vectors are used |
| `needle_results.json`, `needle_heatmap.svg`, `long_memory_results.json` | Long-text and long-memory behaviour |
| `index_decision_*.json` | Why each index version was activated (they name reports kept in git history) |
| `mumbai_audit_live.json` | Audit of the Mumbai pilot data |
| `source_manifest.csv`, `web_sourced/` | Sources, build script, leakage check, splits and failure analysis of the web-sourced queries |
| `reports/web_sourced_set.json`, `reports/seed_set.json` | Web-sourced and seed set results on the live index (aggregate only) |
| `languages22/` | Name lookup, probe and example-query results in all languages |

Full report: [`docs/param2_capability_evaluation.md`](../param2_capability_evaluation.md).
