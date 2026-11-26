# Corpus tooling evidence

[The corrected pilot results](correction-results.md#approved-umans-checks-completed) record the completed six-check Umans batch. **Ser and arrepentirse are accepted: 558 cells**, with [saved snapshots](../../../corpus/accepted-pilot/index.json). Llover remains blocked by 123 failed cells and 64 missing usable reviews; [the disagreement packet](llover-disagreement.md) preserves exact evidence and primary-source context. A ten-entry cohort is prepared for a $4.50 cap and awaits authorization. No production release exists.

[The latest checking results](umans-review-results.md#replacement-batch-completed--19-november-2026) record all twelve authorized replacement reviews, estimated retry spend of $0.09274830 and the first accepted pilot entry: **ser, 279 cells**. Arrepentirse has twenty unresolved GPT flags and llover has eighty-one; all original judgments and failed responses are retained. No full-corpus release exists. [The summary](umans-schema-retry-summary.json) binds the current counts and usage.

The bounded packaging-boundary preservation audit is reproducible with
`python -m tooling.production.preservation`. The 26 November 2026 saved output
had 947 observed passed states with matching entry and full-manifest hashes, but
the audit is incomplete: no trusted complete expected approved-state set has
been established, and three pinned entries (`es:entry-05916`, `es:entry-07800`,
`es:entry-09391`) lack a saved state and entry. A run without the expected set,
or with missing saved pins, exits nonzero rather than reporting success. The
audit does not re-run reviews, establish full preservation, certify linguistic
quality, or authorize release; older approval evidence remains to be
investigated.

[Earlier pilot results](pilot-results.md) cover generation, lossless envelope reconstruction and the first checker. [The latest check log](umans-schema-check.log) records strict TypeScript checking, architecture lint, ten foundation tests and twenty-seven corpus tests. [Pipeline instructions](../../corpus-pipeline.md) explain reproduction and blind checking. Saved source inventory, build requirements, requests, final responses and provenance records are under [corpus](../../../corpus/).
