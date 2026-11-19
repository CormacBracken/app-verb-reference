# Frozen historical pilot usage baseline

The retained three-verb pilot consumed **1,507,479 input plus output tokens** across **79 provider attempts with recorded usage**. Two of three entries were accepted: `ser` and `arrepentirse`; `llover` remained unresolved. This gives **753,739.5 recorded tokens per accepted entry**, with all three attempted verbs and failed/retried requests included. The exact retained total agrees with the issue's approximate “1.5 million” figure: it is 7,479 tokens higher than the rounded value.

`corpus/benchmark/baseline.json` contains every counted attempt's path, raw-file SHA-256, provider/attempt identity, raw usage and normalized totals. It records the historical baseline only. No historical ledger, response, candidate, acceptance artifact or measurement was modified. The [accepted pilot index](../../../corpus/accepted-pilot/index.json) is the authority for the two saved accepted entries; it explicitly disclaims a production release.

| Provider | Attempts | Input | Output | Combined |
| --- | ---: | ---: | ---: | ---: |
| Umans | 47 | 385,990 | 583,523 | 969,513 |
| OpenAI account | 32 | 456,683 | 81,283 | 537,966 |
| Total | 79 | 842,673 | 664,806 | 1,507,479 |

| Work | Attempts | Combined tokens |
| --- | ---: | ---: |
| Initial/correction generation excluding whole-entry truncations | 21 | 408,715 |
| Checking, including retries and malformed attempts | 55 | 960,430 |
| Failed whole-entry generation | 3 | 138,334 |

Initial generation/checking accounts for 1,165,634 tokens and correction generation/checking for 341,845. Checking is the largest recorded cost driver. The total includes 92,928 cached input tokens and 415,670 reasoning output tokens **as subsets**, never added to their parent input/output counts.

## Counting and deduplication

Read JSON files only from these retained raw-response directories:

- `corpus/generation-pilot/responses/` (15)
- `corpus/generation-pilot/review-responses/` (43)
- `corpus/correction-pilot/responses/` (6)
- `corpus/correction-pilot/review-responses/` (12)
- `corpus/generation-pilot/failed-whole-entry/*.response.json` (3)

Deduplicate by `(provider, provider response id)` where the response exposes an ID; account responses use their job-hash filename stem. No duplicate raw responses were found. Normalize `prompt_tokens`/`completion_tokens` to input/output for Umans; retain `input_tokens`/`output_tokens` for account responses. Sum input plus output once per response. Preserve cached/reasoning details separately.

Cross-check the generation, correction and accepted combined ledgers plus the two accepted per-entry ledgers. Their union contains 62 unique run IDs, all with corresponding raw responses. They repeat 111 run copies, which are not counted again. The 79 raw responses include 17 attempts absent from the usable-run union; counting only ledgers would omit paid/truncated/malformed attempts. Plan reservations and review summaries are neither executed calls nor extra usage and are not added to response totals. Cohort-1, account probes and implementation/delegation are outside this historical three-entry scope.

## Spend and unknowns

At the historical recorded [Umans list-price basis](../corpus/paid-pilot-proposal.md) of $0.15 input and $0.60 output per million tokens, the 47 Umans responses imply **$0.40801230** before cache discounts, taxes or account charges. This is an uncached list-price estimate, not an invoice or a newly verified rate. OpenAI used account allowances/credits; no defensible dollar conversion was retained. Overall invoiced spend and whole-pilot elapsed time remain unknown. Unretained work is not assigned fabricated tokens or zero cost.

## Independent sample check

`python -m tooling.benchmark.sample --verify` passes. There are exactly 100 unique frozen CORPES IDs: 25 sampled from each frequency third and 25 distinct challenges. All 25 challenges happen to lie in the top third, yielding total inventory strata of top 50, middle 25, bottom 25. Cohorts must be reported separately to avoid presenting challenge enrichment as a random frequency sample. Canonical sample SHA-256: `5d603da0d37189ff22592839e58ab5f21e66f7f2ec4eed9bad934d02b0278928`.
