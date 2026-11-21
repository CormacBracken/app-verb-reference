# Highest-frequency production checkpoint review

Fixed point: `a52d5b5480982e173071285cab05f6fe7b70a16c`, the implementation session's starting HEAD. Reviewed the staged checkpoint and subsequent working-tree corrections before committing. The task remains in progress; this review does not certify completion of the 3,431-entry cohort.

Both independent code-review axes used fresh GPT-6.1 Terra low-effort account subagents, following the maintainer's reviewer override. The repository has no `docs/agents/issue-tracker.md`; the live Beads parent and child specifications, AGENTS.md, CONTEXT.md and corpus documentation supplied the specification and standards. Generated linguistic decisions received separate hash-bound linguistic reviews.

## Standards

The initial review identified unsynchronized spending reservations, insufficient saved-evidence binding and an unverified dictionary cache. Follow-up review identified interruption metadata and escalation retention problems. These were corrected before the final review.

Final reviewer report: “No remaining blockers found in the final recovery changes. The earlier interruption and stale-source concerns are addressed.”

## Spec

The initial review identified a concurrent-spend cap violation, insufficient source/request binding and whole-batch failure on an ambiguous source result. Follow-up review identified metadata publication ordering and reuse of stale source tables after a current import failure. These were corrected before final review.

Final reviewer report: “The two remaining blockers are fixed in the live code: review metadata is saved before lexicon publication, and failed current imports cannot fall back to archived source tables. I found no further substantive blocker in this focused review.”

The cohort remains incomplete: 45 usable entries and 3,386 unfinished identities. Difficult cases remain pending for Sol under the maintainer's explicit instruction; the saved source extracts for ser, estar, poder and haber are not completed lexical entries. No reduction of inventory or release authorization is inferred.

Remaining findings: Standards 0; Spec 0 within the delivered checkpoint. Whole-cohort acceptance remains unmet.


## 21 November continuation review

Baseline: 4ad4a45; focused production source changes through the current worktree.
Independent fresh GPT-6.1 Terra low agents reviewed Standards and Spec separately.

Standards: no documented violations; one judgment-call duplicated required-use
count was replaced by the loaded requirements count.

Spec: request/record/source binding, deterministic sample holds, response receipt
binding, diagnostic bypass through an extra unit, and incomplete dictionary
source lists were corrected. Targeted rechecks confirmed the reported gaps
closed. Dispatch verifies original source lists; saved receipts retain offline
rebuild independence from the archives. Historical receipt migration is explicit.
Thirteen focused approval-boundary tests pass, including malicious paid material,
changed responses, empty sources, sample holds and offline admission. Full cohort
completion remains unfinished; this review does not approve missing corpus data.

Final source delta review (Terra low, separate Standards/Spec agents): no findings in the fixed 13-control fault-injection fixture or sourced difficult-case corrections. Complete Python suite: 62 tests pass. Typecheck/import lint/JS suite pass with 8 GB Node heap; default 4 GB heap exhausted. Linguistic approval remains separate and current-hash bound; new ser/estar/poder proposals are not approved by this source review.

Final delta rechecks: both source reviewers found no new issues in explicit subjectless predicates and inference provenance. The Spec reviewer found that the new lookup test omitted learner scope suffixes in its exact English expectations; those expectations were corrected and the reviewer confirmed resolution. Linguistic evidence reviews separately approved ser/estar and resolved poder command scope from Manual 42.2.2f; earlier pending/dispute outcomes remain saved. Haber is still unresolved after an independent targeted source review.

Final checks on the stable 947-entry bundle: full npm check passed with 8 GB Node heap; all 62 Python tests and 21 individual JavaScript tests passed. New ser/estar and corrected poder lookup expectations went from red before integration to green afterward. Final saved report and every bundle file replayed byte-identically without network or original archives.

## Efficiency revision (app-70s, 2026-11-21)

Standards: Terra low found no actionable standards or maintainability findings, including a narrow recheck of the selector and deterministic supervisor.

Spec: Terra low found that ordinary imported records were incorrectly treated as exceptional, and that deterministic waits were only documented. Corrected the selector using meaningful scope, principal parts and actual simple forms; added a real subprocess supervisor with logs and completion checkpoints. A second review found missed stem-changing irregulars; fixed against the existing regular rules and added a real pensar regression. Final narrow recheck found no further gaps.

Validation: `NODE_OPTIONS=--max-old-space-size=8192 npm run check` passed (TypeScript, imports, JavaScript and 70 Python tests). Targeted tests cover actual redactar/datar compact diagnostics, pensar broad coverage, old/new approval contracts, grouping, preflight metadata, separate US$6 caps, uncertain exposure and real subprocess success/failure. No token benchmark or paid measurement pilot was added.
