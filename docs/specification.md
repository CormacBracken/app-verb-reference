# Offline Spanish verb-reference specification

Status: updated 25 November 2026 for the lean release plan. The app foundation and earlier corpus tooling exist; the lean transition, full-inventory processing and release acceptance remain future work.

This index is the implementation entry point. Beads resolution comments hold the canonical decisions; this document points to them rather than copying the specification into another source of truth. Use `bd --sandbox comments <id>` to read a linked decision's consolidated resolution. [The passive issue export](../.beads/issues.jsonl) preserves a reviewable snapshot; use the live tracker for claims and dependencies.

## Decision index

| Area | Canonical decision |
| --- | --- |
| Source, eligibility, frequency, regional patterns and category/preset inventory | [Define Spanish verb coverage, frequency ordering, regional profiles, and learner presets](beads:app-vs7.3) |
| Lean sources, partial content, bounded checks, transition and first-release scope | [A lean route to a releasable Spanish verb reference](beads:app-zbo) |
| Search, single inline expansion, grouped tinted forms, glosses, settings and defaults | [Explore verb selection, readable tables, and tense filtering](beads:app-vs7.5) |
| Complete user-language availability, device matching, remembered overrides and future separate builds | [Define shared user-language fallbacks and target-language build boundaries](beads:app-vs7.6) |
| Four runtime modules, tooling, stable cells, asynchronous bundled lookup, build-time validation and preferences | [Choose clear module contracts and linguistic-data boundaries](beads:app-vs7.7) |
| Earlier acceptance and performance decisions, where not superseded by the lean plan | [Set specification acceptance, testing, and store-readiness boundaries](beads:app-vs7.9) |

The [domain glossary](../CONTEXT.md) defines the shared vocabulary. The [interaction prototype](../prototypes/verb-reference.html), presentation D, illustrates the reviewed interaction; its fixtures are unverified and its browser behavior does not establish native acceptance.

## Evidence and reproduction

- [Toolchain verification](../toolchain-smoke/VERIFICATION.md) and [reproduction commands](../toolchain-smoke/README.md): disposable Expo fixture on Android 11/API 30 emulator. Physical Pixel 2, production corpus and production signing remain unverified.
- [CORPES inspection](../research/corpes-inspection.md) and [read-only inspection script](../research/inspect_corpes.py): pinned source identity, schema, measured breadth, screening and annotation limitations. The raw input is supplied separately.
- [Spanish inventory research](../research/spanish-inventory.md), [frequency-source comparison](../research/frequency-source.md) and [toolchain research](../research/toolchain.md): historical evidence feeding the decisions. Later consolidated decisions supersede earlier unresolved alternatives.
- [Acceptance checklist](acceptance.md): evidence to collect during implementation and release preparation. An unchecked item is future work, not a claim that the fixture verified the product.

## Implementation handoff

The [lean planning map](beads:app-zbo) supersedes the earlier per-entry approval and complete-cell coverage requirements. Its resolution comments are canonical. The existing [implementation epic](beads:app-5u1) and its milestones are historical work references; they have not automatically been revised or superseded. Reconcile their instructions with this plan when execution begins.

1. Preserve previously approved forms and glosses, inventory identities and frequency order before retiring historical review receipts and evidence. Retain useful shared pipeline code and remove or adapt obsolete approval machinery, documentation and tests.
2. Process the complete 10,291-entry inventory using the agreed sources and generator. Include entries with displayable forms or established absences; omit entries with neither. Preserve approved content, fill safe gaps, generate best-effort per-cell glosses from short meanings and leave unsupported forms unavailable. Retain internal source-versus-generated markers.
3. Adapt packaging and app behavior for partial entries, established absences, both regional profiles, search, filtering, settings and offline lookup. Apply the presentation decisions in [Define incomplete entries and generated-form labels](beads:app-zbo.2).
4. Run whole-corpus structural checks and the frozen 100-verb linguistic inspection, plus the targeted rechecks and app flows in [Set a bounded release check and stopping rule](beads:app-zbo.3). Fix serious and systemic errors before stopping.
5. Resolve applicable source rights and provide required notices with the distribution, without an in-app credits screen. Install and exercise the offline release on a physical Pixel 2 and review performance under the [acceptance checklist](acceptance.md).

This is a plan, not authorization for production work or paid model calls. Store preparation and publication are deferred. Packaging and storage choices remain implementation decisions within the agreed contracts and device measurements.

## Specification completion

The original planning map is historical. The lean map records the later decisions and their scope. Production tests are not prerequisites to finishing the plan; they are required for the release itself. Toolchain feasibility has separate fixture evidence.

Actual store submission, account creation, uploads, hosted privacy-policy publication and account-dependent distribution tests remain deferred. Additional target-language implementations and the iPhone port remain outside this effort.
