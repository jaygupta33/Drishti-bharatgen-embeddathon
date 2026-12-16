# Data
- `raw/` (git-ignored): cached API responses, one file per request. Makes ingestion resumable and reproducible. `failed_*.jsonl` = failed-request queue.
- `processed/`: normalized JSONL per source, `merge_log.jsonl` (every merge / coordinate replacement and why), `audit_report.json`, `audit_sample.md`.
- `pata.sqlite` (git-ignored): places, aliases, sources (with license and revision), attributes (three-state with method + evidence), landmarks, images, model-call log, feedback.
- `index/` (git-ignored): versioned vector index `vYYYYMMDDTHHMMSSZ/{vectors.npy, ids.json, manifest.json}` + `CURRENT` pointer (switched atomically). `calibration.json` only after a real dev-set calibration.
- `cache/embeddings.sqlite` (git-ignored): content-addressed **document** embedding cache. User queries are never cached.
