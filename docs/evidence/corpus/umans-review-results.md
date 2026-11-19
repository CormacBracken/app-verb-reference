# Umans pilot checking — 19 November 2026

The user approved the fifteen prepared blind Umans checks with a **$0.16** cap. All fifteen requests were sent once against the saved, unchanged ser/llover/arrepentirse candidates using pinned DeepSeek V4.1 Flash 1017 at high effort. Reported usage corresponds to **$0.093363** at published uncached list prices, not an invoice. The [authorization](umans-review-approval.json), [summary](umans-pilot-review-summary.json), [final responses](../../../corpus/generation-pilot/review-responses/) and [result records](../../../corpus/generation-pilot/review-results/) are retained. Model reasoning and credentials are excluded.

## Outcomes

| Outcome | Requests | Treatment |
| --- | ---: | --- |
| Complete, well-formed review | 3 | Add valid per-cell receipts to the provenance ledger |
| Output limit reached | 11 | Preserve failure and usage; no approval |
| Invalid verdict value | 1 | Preserve malformed reply; no approval |

The initial 8,192-token cap was too small for this high-reasoning checker: several replies consumed the entire allowance in reasoning, leaving no final verdicts. The malformed reply used `eligible` instead of the required `pass`/`fail`/`uncertain` eligibility value. It was not normalized into approval, even though its cell rows used valid values. No unchanged linguistic failure was retried and no exception was granted.

Across the 837 pilot cells, the usable records provide:

- **87 cells approved by both models**: 64 ser cells and 23 llover cells.
- **64 disagreements**: GPT rejected llover cells that the usable Umans reply approved. GPT's reasons include omitted figurative/personal uses; Umans treated those cells as unavailable under an exclusively impersonal analysis. These are conflicting model judgments, not an established linguistic conclusion.
- **686 cells without a usable Umans review** because the containing requests were truncated or malformed.

All prior GPT failures remain: 20 arrepentirse cells and 81 llover cells. The [current ledger](../../../corpus/generation-pilot/ledger.json) includes only admissible receipts, while raw failure evidence remains separate and linked. [Release validation](../../../corpus/generation-pilot/review-validation.json) deliberately reports **0/3 supplied entries accepted**. No partial-corpus production release or reduced-coverage approval exists.

Total reported list-price estimate across generation and this checking batch is **$0.26487510**. GPT generation/checking consumed existing account allowances/credits separately.

## Authorized larger-cap probe and replacement proposal

The user approved [twelve larger-cap retry requests](../../../corpus/generation-pilot/retry-plan.json) under a $0.31 cap, with a single-request probe first. The [authorization](umans-retry-approval.json) is retained. The probe finished normally at 12,560 output tokens, but its eligibility verdict again used `eligible`. All 64 cell rows used valid verdict values; the entire malformed review remains inadmissible. No new receipt was added. [Probe usage and outcome](umans-retry-probe-summary.json) estimate **$0.00906450**, bringing total generation/checking estimates to **$0.27393960**. The remaining eleven original requests were not sent.

The instruction named the allowed dimension values but did not explicitly repeat them for eligibility. New prompts now explicitly require `pass`/`fail`/`uncertain` for eligibility and include an example. This addresses the observed ambiguity without converting any prior malformed judgment into approval. Historical prompt hashes remain admissible; unknown prompts still fail validation. Candidates, fingerprints, model pins, effort and blind review contexts are unchanged.

[Twelve replacement requests](../../../corpus/generation-pilot/schema-retry-plan.json) are prepared with the clarified instruction and a 32,768-token output cap. Their maximum is **$0.30674235**. Including the spent probe, the conservative retry maximum is **$0.31580685**; a revised **$0.32 total retry cap** is awaiting authorization. This replaces the eleven unsent old requests and includes a fresh review of the malformed probe scope. Test one replacement before the remaining eleven. No replacement has been sent. Existing GPT failures and all prior evidence remain intact.

The tooling now defaults new reviews to the larger cap and explicitly records it per run; historical 8,192-token records remain valid. Tests verify that enlarging the budget preserves earlier approvals. Scoped correction generation can accept target-specific feedback, while review requests reject earlier checker feedback. No correction generation was run in this checkpoint.

## Checks and remaining work

[The latest check log](umans-schema-check.log) records strict TypeScript checking, architecture lint, ten foundation tests and twenty-seven corpus tests. The CLI help check also passed. Existing source inventory and runtime UI/fixture are unchanged. The corpus milestone remains in progress: missing checks, disagreement/correction handling and full-corpus scale-up are unresolved.

## Replacement batch completed — 19 November 2026

The user approved the revised **$0.32 total retry cap**, including the spent malformed probe. The [amended authorization](umans-schema-retry-approval.json) binds the twelve replacement job hashes and reserves the remaining $0.31093550. A single replacement probe passed strict validation before the remaining eleven were sent. All twelve replacement responses were complete, structurally valid and reported passing verdicts. Raw replies, usage and result records remain alongside the original failures; no prior evidence was replaced.

[The replacement summary](umans-schema-retry-summary.json) records **115,508 prompt / 110,596 completion tokens**, estimated at **$0.08368380** at uncached list prices. Including the earlier malformed probe, retry estimates total **$0.09274830**, below the $0.32 cap. Total estimated paid pilot usage across generation and checking is **$0.35762340**, not an invoice. GPT account usage remains separate.

| Candidate | Both-model passing cells | Unresolved disagreements | Entry accepted |
| --- | ---: | ---: | --- |
| ser | 279 | 0 | Yes, saved pilot candidate |
| arrepentirse | 259 | 20 | No |
| llover | 198 | 81 | No |

All 837 pilot cells now have usable judgments from both models. The ledger retains every previous admissible receipt, including failures; no invalidation or exception was granted. Ser is the first accepted pilot entry. The other candidates remain blocked by the original GPT judgments. The intended inventory is still 10,291 entries, and no full-corpus release or reduced-coverage approval exists.

Targeted correction generation now uses the already authorized GPT account. Arrepentirse targets the twenty flagged cells. Llover includes the entire candidate because the disputed categorical restriction also appears in related personal cells outside the original flagged scopes. Generator-only feedback is marked as earlier model judgment to assess critically; it will not be shown to independent checkers. Original candidates remain immutable. These new generations are candidates and need fresh checking wherever their content changes.
