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

## Concrete retry proposal

The [twelve prepared retry requests](../../../corpus/generation-pilot/retry-plan.json) cover only the incomplete/malformed Umans scopes. They retain the pinned model, high effort, blind context, coverage requirements and candidate fingerprints. The output cap is **32,768 tokens including reasoning**. Their exact conservative maximum is **$0.30618435**, requiring a new **$0.31** authorization. No retry has been sent.

Run a representative higher-cap request first; inspect completeness before continuing the remaining authorized requests. A larger cap does not guarantee a well-formed or favorable review. Retain all previous failed records, usable approvals and GPT linguistic failures. Completing missing Umans reviews will not automatically resolve the existing linguistic disagreements.

The tooling now defaults new reviews to the larger cap and explicitly records it per run; historical 8,192-token records remain valid. Tests verify that enlarging the budget preserves earlier approvals. Scoped correction generation can accept target-specific feedback, while review requests reject earlier checker feedback. No new correction generation was run in this checkpoint.

## Checks and remaining work

[The check log](umans-review-check.log) records strict TypeScript checking, architecture lint, ten foundation tests and twenty-six corpus tests. The CLI help check also passed. Existing source inventory and runtime UI/fixture are unchanged. The corpus milestone remains in progress: missing checks, disagreement/correction handling and full-corpus scale-up are unresolved.
