# Highest-frequency production work

This directory retains actual generation work for `app-5u1.2.2.5`, separately
from historical benchmark/pilot/checker records. It is not cohort completion.
The authoritative cohort is inventory positions 1–3431, saved in `../cohorts.json`.

Routine compact enrichment uses Umans `umans-deepseek-v4.1-flash-1017` with
explicit `reasoning_effort=low`, an 8192 total completion-token cap and fresh
messages per batch. Dictionary extraction, exact identities and morphology
imports use deterministic code. The initial two new entries received independent
GPT-6.1 Sol medium review. On 20 November 2026 the maintainer changed subsequent
independent production review to GPT-6.1 Terra at light effort (the tool's `low`
setting), through the existing production input-unit contract. Earlier review
identities and settings remain intact; routine generator settings are unchanged.
Shared construction approvals remain bound to their existing inputs.

`paid-usage.json` saves official current rates, the $2 ticket authorization,
prior-spend evidence, complete reservations and returned usage. An unresolved
reservation remains charged at its maximum. Failed or truncated requests are
never automatically retried. Existing account review costs are unavailable,
not reported as zero. Historical high-effort checker pins are unchanged.

`representative-*` retains the actual initial generation request, source evidence,
provider response, compact decisions, source tables, expanded candidates and
review checkpoint. The provider response may include generator reasoning and
must not be provided to independent reviewers. `*-dispositions.json` preserves
evidenced adjudications without altering original provider decisions.

The representative batch produced trabajar and salir. Their controls established
that the current routine task is suitable only for directly glossed nonpronominal
personal exact-source matches. Arrepentirse's sparse form-of evidence and llover's
restricted personal/weather distinction require targeted escalation; existing
reviewed control records remain unchanged. `scope-escalations.json` records this
boundary. Later batch escalation files retain individual unresolved identities.

Reproduce the saved-input import without additional model use:

```sh
python -m tooling.production.enrichment_import representative
python -m tooling.production corpus/production /tmp/highest-rebuild
```

Already integrated identities are retained rather than overwritten. Ordinary
offline rebuilding uses the production lexicon, rules and templates; neither
provider access nor source archives are required. Fresh source extraction needs
the pinned local Kaikki archive and installed conjugator compiler dependencies.
Bounded batch evidence retains the exact selected original dictionary entries
and line hashes. Extraction reads the pinned archive directly; import verifies
its original lines, the request dictionary, paid request identity and saved
answer before accepting compact decisions. A local scan cache retained during
early production is ignored and is no longer trusted or reused.

Fresh generation is explicit and incurs external API cost only at dispatch:

```sh
python -m tooling.production.enrichment prepare BATCH LEMMA ...
python -m tooling.production.enrichment dispatch BATCH
python -m tooling.production.enrichment_import BATCH
```

Successful generation and full morphological/English expansion do not themselves
approve an entry. Independent review evidence is saved in `../review-evidence/`;
the existing resumable production runner determines usability and bundling.

## Worker policy from 21 November 2026

The maintainer approved `../worker-policy.json` for the remainder of this ticket
and for `.6` and `.7`. It supersedes the earlier requirement for Terra/Sol or a
different model on every routine review. DeepSeek Flash 1017 low performs routine
generation, separate fresh-context substantive review and triage. Review inputs
exclude generator reasoning and prior verdicts. Deterministic code handles
scheduling, full mechanical checks and accounting; no persistent account-model
review coordinator is needed. Sol is reserved for narrowly assigned work.

Terra low handles disputes, uncertain inferred assignments and a deterministic
5% sample (stable numeric entry ID divisible by 20). Sampled passes remain
pending Terra review. A substantive sample defect holds the affected pattern
until correction and targeted review. Earlier valid reviews remain intact.
Historical checker pins and the separate $2 cap per ticket are unchanged; paid
review and retries use the same ledger as generation.

For this highest-frequency ticket, prepare and execute a bounded review:

```sh
python -m tooling.production.compact_review prepare REVIEW --batch BATCH
python -m tooling.production.enrichment dispatch REVIEW
python -m tooling.production.compact_review import REVIEW
```

The dispatcher reserves the maximum request cost before network access. The
review importer binds verdicts to the paid request, returned model, response,
source evidence and exact lexical input hash. Generation responses cannot serve
as review. Missing or uncertain judgments remain pending, and disputes are
preserved. Review compact forms and diagnostic English examples; full 279-use
coverage remains a deterministic build-time check. The existing paid dispatcher
is scoped to this ticket; `.6` and `.7` must initialize their own cohort directory
and ledger before paid execution, never reuse this ticket's budget.

Source reuse during this run is an in-memory cache populated from a fresh scan
of the SHA-pinned original archive, including exact full entries and original
line hashes. It does not read the old on-disk cache. Dispatch validates complete
source lists and records their fingerprint in the spending ledger. Admission
checks that receipt, the pinned source identity, frozen full-record/context
bindings and the recorded provider-response fingerprint. Saved-input offline
rebuilding therefore needs neither provider access nor the original archives.
Legacy receipts explicitly record their after-dispatch verification migration.

## Budget-bound checkpoint, 21 November 2026

The authorized paid run has stopped. All 3,431 cohort identities remain in
`report.json`: 1,165 have complete morphology and English content; 947 have
current independent approval and are bundled for lookup. The other 2,484 remain
unresolved. This is not cohort completion. The original 45 committed lexical
records are unchanged. Ser, estar and poder have corrected, current independent
approvals and are bundled. Haber still has 120 personal compound uses awaiting scope adjudication
after targeted independent source review.

Known external API charges total $1.968326742. Three uncertain reservations
($0.031279650) remain charged at their maximum, bringing charged exposure to
$1.999606392 against the $2 cap, with $0.000393608 remaining. A final singleton
review failed on DNS and remains uncertain. No useful bounded call fits the
remainder. `paid-usage.json` retains every request receipt and reservation;
`continuation-events.jsonl` retains execution stops and local outcomes.

`continuation.py` and `recover-small-reviews.py` preserve the actual operational
scripts. They are explicit paid execution tools, not part of offline rebuilding;
do not run them to reproduce the saved bundle. Resume requires fresh budget
authorization and inspection of saved pending work. The current ticket is blocked
by its external API cap. There is no paid production process left running.

Validation: the complete 945-entry saved report and bundle replayed byte for
byte with network calls forbidden and original source archives unavailable.
The default 4 GB Node heap failed during TypeScript checking; the 8 GB retry
passed typechecking, import lint and both JavaScript test files. Production
fault-injection tests now use their fixed original 13 controls instead of
rebuilding the growing corpus repeatedly. All 62 Python tests passed in
102 seconds; full production coverage is checked separately by the saved build.
Earlier difficult-case disputes remain preserved. The corrected ser/estar/poder
records now have current approvals, including explicit subjectless Spanish
predicates and the sourced estate command. Haber remains unpublished.

The final 947-entry report and complete bundle also replayed byte for byte
offline. Compiler-memory follow-up: app-52h.

Final validation: `NODE_OPTIONS=--max-old-space-size=8192 npm run check`
passed, including 62 Python tests. See `validation-final.json` and
`validation-full-check.log`. No network/model call is part of this check.
