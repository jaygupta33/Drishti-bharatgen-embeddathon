# Questions for organizers (send via the official Techfest Doubt section)

Pata currently uses the **safe baseline**: confirmed metadata filters → direct cosine. Optional ranking ideas stay disabled until we get answers.

1. Are user-confirmed metadata eligibility filters, geographic distance calculations and direct cosine similarity permitted?
2. Is any deterministic score fusion (e.g. BM25 + cosine) a prohibited re-ranker? Is a standalone keyword baseline allowed **for evaluation only**?
3. Is aggregation across aspect-specific Param 2 embeddings permitted? Is document-to-document similarity of stored vectors supported/allowed (Place Twin uses it)?
4. Are deterministic entropy/coverage-based question selection and rule-based clue verification permitted?
5. Could public datasets be fetched before 6 PM, or must ingestion begin after the official start?
6. Can generated embeddings and cached evaluation query vectors be retained after the API window for offline judging?
7. Will judges have extended API access to test fresh queries after submission?
8. Official contract details: model/version, embedding dimension (we observe 2048), query/document task mode or instruction prefix, token limit, batch limit, rate limit, quota, allowed caching.
