# Offline Spanish verb-reference specification

Status: confirmed 18 November 2026. The planning map is complete. The app foundation is implemented; corpus tooling is implemented and the three-entry pilot has two accepted entries. Llover remains blocked by checking disagreements. Full-corpus and product acceptance remain pending.

This index is the implementation entry point. Beads resolution comments hold the canonical decisions; this document points to them rather than copying the specification into another source of truth. Use `bd --sandbox comments <id>` to read a linked decision's consolidated resolution. [The passive issue export](../.beads/issues.jsonl) preserves a reviewable snapshot; use the live tracker for claims and dependencies.

## Decision index

| Area | Canonical decision |
| --- | --- |
| Source, eligibility, frequency, regional patterns and category/preset inventory | [Define Spanish verb coverage, frequency ordering, regional profiles, and learner presets](beads:app-vs7.3) |
| Generator/checker independence, pinned models, approvals, corrections and maintainer exceptions | [Define independent two-model verification and disagreement handling](beads:app-vs7.4) |
| Search, single inline expansion, grouped tinted forms, glosses, settings and defaults | [Explore verb selection, readable tables, and tense filtering](beads:app-vs7.5) |
| Complete user-language availability, device matching, remembered overrides and future separate builds | [Define shared user-language fallbacks and target-language build boundaries](beads:app-vs7.6) |
| Four runtime modules, tooling, stable cells, asynchronous bundled lookup, build-time validation and preferences | [Choose clear module contracts and linguistic-data boundaries](beads:app-vs7.7) |
| Implementation/release acceptance, test scope, performance goals and future store preparation | [Set specification acceptance, testing, and store-readiness boundaries](beads:app-vs7.9) |

The [domain glossary](../CONTEXT.md) defines the shared vocabulary. The [interaction prototype](../prototypes/verb-reference.html), presentation D, illustrates the reviewed interaction; its fixtures are unverified and its browser behavior does not establish native acceptance.

## Evidence and reproduction

- [Toolchain verification](../toolchain-smoke/VERIFICATION.md) and [reproduction commands](../toolchain-smoke/README.md): disposable Expo fixture on Android 11/API 30 emulator. Physical Pixel 2, production corpus and production signing remain unverified.
- [CORPES inspection](../research/corpes-inspection.md) and [read-only inspection script](../research/inspect_corpes.py): pinned source identity, schema, measured breadth, screening and annotation limitations. The raw input is supplied separately.
- [Spanish inventory research](../research/spanish-inventory.md), [frequency-source comparison](../research/frequency-source.md) and [toolchain research](../research/toolchain.md): historical evidence feeding the decisions. Later consolidated decisions supersede earlier unresolved alternatives.
- [Acceptance checklist](acceptance.md): evidence to collect during implementation and release preparation. An unchecked item is future work, not a claim that the fixture verified the product.

## Implementation handoff

The separate epic [Implement and verify the offline Spanish verb-reference Android app](beads:app-5u1) contains these milestones. Dependencies live in Beads. Foundation and fixture work precedes corpus/tooling and native UI work; real lookup follows accepted corpus artifacts; integrated acceptance joins lookup and UI; physical-device and release preparation follow integration. Split milestones when actual work exposes a need, preserving independently testable outcomes.

1. [Establish the app foundation, module contracts, and representative fixture](beads:app-5u1.1)
2. [Build corpus import, generation, independent checking, and the accepted Spanish corpus](beads:app-5u1.2)
3. [Implement bundled linguistic lookup and application behavior](beads:app-5u1.3)
4. [Build the native learner interface and persistent settings](beads:app-5u1.4)
5. [Verify integrated Maestro journeys and packaged offline operation](beads:app-5u1.5)
6. [Verify physical Pixel 2 behavior, performance, and release preparation](beads:app-5u1.6)

Creating the handoff does not start production work or paid model calls. Read repository instructions, claim the next ready issue and consult its decision references when implementation begins. Concrete file/chunk/database packaging and storage-library selection remain implementation choices within the agreed contracts and Android 11 measurements.

## Specification completion

The planning map closed after the final acceptance decision was confirmed and resolved, all eleven children were closed, this index/checklist and implementation dependencies were reviewed, and no in-scope question remained. Production tests are not prerequisites to finishing this plan. Toolchain feasibility has separate fixture evidence.

Actual store submission, account creation, uploads, hosted privacy-policy publication and account-dependent distribution tests remain deferred. Additional target-language implementations and the iPhone port remain outside this effort.
