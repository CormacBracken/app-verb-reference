# Spanish corpus development artifacts

These are intended inventory and review requirements, **not an accepted corpus**. Use the [pipeline instructions](../docs/corpus-pipeline.md) and [current evidence](../docs/evidence/corpus/README.md).

`inventory.json` derives from the Real Academia Española / ASALE CORPES XXI frequency dictionary, user-downloaded 18 November 2026 from [the RAE source](https://www.rae.es/corpes/assets/rae/files/corpes/diccionario_frecuencias_corpes_alfa.tsv), SHA-256 `16203075050080abd4e5eabe35db5723bc74563707ea62244e48d94ba17d38cb`. Its header declares [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Preserve attribution and that license for this derived frequency inventory. Modifications: selected exact V lemmas, screened single infinitives, quarantined excluded labels, retained native totals, assigned opaque entry IDs and ordered by count then Unicode lemma. No source counts were inferred or reassigned. Corpus annotation may contain mistakes; candidate shape is not linguistic approval. This notice concerns derived source data, not a new license declaration for application code.

The standalone build definition and requirements are generated from `tooling/corpus/inventory.py`; keep them synchronized with that declaration. Prepared pilot requests contain independent coverage requirements and source identities, no credentials, no generated forms and no prior reviews. Each plan records its authorization state; the larger-limit probe failed verdict validation, and the amended schema-retry plan was then approved and completed. All earlier failures are retained.

The [three-entry generation pilot](generation-pilot/) retains complete candidate content, model responses without reasoning, explicit failures/normalizations and independent GPT judgments. The original ser candidate has both-model approval for all 279 cells; its original arrepentirse and llover candidates remain unaccepted. All pilot candidates remain excluded from runtime imports. See [pilot results](../docs/evidence/corpus/pilot-results.md) before reusing them.

[Corrected candidates](correction-pilot/) preserve the original generation artifacts and history. Fresh GPT checks pass all 283 changed cells; completed Umans checks accept corrected arrepentirse while llover remains blocked. See [correction evidence](../docs/evidence/corpus/correction-results.md).

[Accepted pilot snapshots](accepted-pilot/index.json) preserve ser and corrected arrepentirse, 558 cells with both-model approval and scoped historical provenance. They are not a production release. [The next-cohort proposal](cohort-1/plan.json) remains unapproved.

The current imported-data checkpoint is documented in [production/README.md](production/README.md). It bundles five complete reviewed entries and explicitly retains the full 10,291-entry target.
