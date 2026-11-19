# Three-entry generation and first-checker pilot — 18 November 2026

The user approved paid Umans generation and GPT-6.1 generation through the existing ChatGPT account. The pilot produced complete, structurally valid candidates for **ser**, **llover** and **arrepentirse**: 279 required cells each, 837 total. **No entry has two-model approval; no production release was assembled.** The app still uses its unverified development fixture.

## Generation

The first three whole-entry Umans requests exhausted their 32,768-token output caps. All final responses and usage are preserved in [failed whole-entry responses](../../../corpus/generation-pilot/failed-whole-entry/) and [the initial summary](whole-entry-generation-summary.json). These failures contributed an estimated $0.0649869 at published uncached list prices and supplied no complete candidate.

The [smaller request plan](../../../corpus/generation-pilot/plan.json) then used five fresh GPT-6.1 Sol/medium account requests for ser and ten Umans DeepSeek V4.1 Flash 1017/high requests for llover and arrepentirse, at most 64 required uses each. Its paid reservation was $0.22164330, under the recorded $0.35 batch cap. Reported Umans usage corresponds to an estimated **$0.10652520**, for **$0.17151210 total generation** including failed attempts. These are list-price estimates, not provider invoices; cache discounts/taxes/account charges may differ. GPT generation reported 47,163 input and 24,758 output tokens, including 8,320 cached input and 259 reasoning-output tokens as separate usage fields. GPT uses existing account allowances/credits rather than a separately configured OpenAI API key.

Five fragments had malformed JSON envelopes. Three flattened detail fields into the root; one emitted adjacent detail/language-pack documents; one omitted the outer detail wrapper. The narrowly scoped generation adapters restored only those wrappers, preserving every form/gloss and recording input/output hashes. Original failures remain in [results](../../../corpus/generation-pilot/results/), with explicit [normalization records](../../../corpus/generation-pilot/normalizations/). Reviews continue to reject malformed JSON strictly. No linguistic exception was used.

[All generation responses](../../../corpus/generation-pilot/responses/), [fragments](../../../corpus/generation-pilot/fragments/), [complete candidates](../../../corpus/generation-pilot/candidates/) and [the provenance ledger](../../../corpus/generation-pilot/ledger.json) are retained. Generation assembly rejects missing, overlapping, unknown or structurally invalid cells. The [generation summary](generation-pilot-summary.json) records usage and coverage. Rebuilding candidates from these saved fragments requires no model calls.

## First independent checker

Fifteen fresh blind GPT-6.1 Sol/medium account requests reviewed all candidate cells plus eligibility, excluding generator identity/reasoning, earlier reviews and the other checker. All fifteen returned complete, structurally valid review records.

| Entry | Cells flagged by GPT | Status |
| --- | ---: | --- |
| ser | 0 | Awaiting independent Umans review |
| arrepentirse | 20 | Withheld pending independent review and correction/disposition |
| llover | 81 | Withheld pending independent review and correction/disposition |

These are model judgments, not independently established linguistic facts. Flags include pronominal/subjectless-use problems and disagreements over personal versus impersonal coverage and grammatical glosses. They must be corrected and freshly checked, or explicitly dispositioned by the maintainer under the settled exception policy. Do not retry unchanged failed judgments until they pass. Original failures remain in [review results](../../../corpus/generation-pilot/review-results/) and the ledger.

GPT checking reported 223,917 input and 20,047 output tokens, with 42,880 cached input and 1,980 reasoning-output tokens reported separately. The [checker summary](gpt-pilot-review-summary.json) records per-entry flags and usage. The release validator deliberately reports **0/3 supplied entries accepted** in [the review validation report](../../../corpus/generation-pilot/review-validation.json): Umans approvals are missing, and the GPT failures remain unresolved. Intended source coverage remains 10,291 entries; three candidates do not establish reduced-coverage release approval.

The [exact Umans review plan](../../../corpus/generation-pilot/review-plan.json) has fifteen requests, a conservative maximum of **$0.158379**, and an initial **$0.16** approval question, since answered affirmatively. The user subsequently authorized this batch and it ran on 19 November; see [the Umans checking results](umans-review-results.md) for actual usage, partial approvals, failures and the new retry proposal. No standing exception, one-off exception or reduced-coverage approval has been granted. Full-corpus scaling should follow pilot correction/verification and a revised cost/throughput plan rather than the obsolete one-request-per-entry estimate.

## Tooling validation

`npm run check` passes strict TypeScript checking, architecture lint, ten foundation tests and twenty-four corpus tests. New tests cover account generation, scoped fragment assembly, missing/overlapping fragments, lossless envelope reconstruction and continued strict review parsing. See [the check log](generation-check.log). Native UI code and the runtime corpus were not changed; no new native acceptance claim follows.
