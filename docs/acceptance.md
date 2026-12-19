# Acceptance evidence checklist

Status: the [lean planning map](beads:app-zbo) and its decision comments supersede conflicting earlier acceptance requirements. The maintainer has accepted the corpus after app-hcf; the [bounded linguistic inspection](evidence/corpus/lean-release-bounded-check.md) is complete. Record packaged-app results on the implementation milestone that performs each check.

## Implementation acceptance

Evidence: [API 30 packaged acceptance](evidence/acceptance-api30/README.md), [corpus pipeline and coverage](corpus-pipeline.md), [bounded linguistic inspection](evidence/corpus/lean-release-bounded-check.md), and closed milestones `app-5u1.2` and `app-5u1.3`. The first preference format is v1; unknown versions reset with a notice rather than migrating a previous format.

Android 11/API 30 emulator evidence is sufficient for implementation acceptance. Record device image/profile, ABI, app/content versions, artifact hash, commands and results. A Pixel 2 emulator profile does not establish physical Pixel 2 behavior.

- [x] Typecheck, appropriate lint, meaningful automated tests and release build succeed, with failures and any applicable explicit maintainer exceptions preserved.
- [x] Behavior/interface tests cover search folding and frequency order; selection transitions; exact-alternative grouping with intact subject/meaning associations; filtering, empty selections and genuine absence; locale/fallback decisions; preference migration, stale IDs, unavailable languages and storage failures.
- [x] Real bundled lookup and content assembly are tested separately from controlled adapters. Packaging choices are measured with the resulting corpus on Android 11.
- [x] Process all 10,291 inventory entries, preserve identities and frequency order, and include entries with a displayable form or established grammatical absence unless the maintainer has excluded them. Record exclusions and entries with neither form nor established absence; partial entries do not require per-entry approval or a complete-cell threshold.
- [x] Check whole-corpus structural integrity, duplicate identities, valid references and contradictions between established absences and displayed forms. Preserve approved forms and glosses, and retain internal source-versus-generated markers.
- [x] Complete the frozen 100-verb benchmark inspection, keeping stratified and challenge results distinct and supplementing risk coverage if needed. For each sample check infinitive and nonfinite forms, at least one person per displayed tense, differing regional profiles, relevant irregular and absence cells, all displayed short meanings and established absence claims.
- [x] Fix serious and systemic findings. After each systemic fix, recheck the failure and at least five fresh related verbs, or all available if fewer; repeat with fresh cases after further failures until clean. Record minor isolated errors for later. Stop only when structural checks, app flows, bounded inspection and targeted rechecks pass.
- [ ] Resolve applicable source rights before distribution and include required source and license notices with the distributed build; no in-app credits screen is required. Retain applicable share-alike terms. No per-entry evidence chain is required.

Distribution-rights qualification: `app-ss7.6` was closed at maintainer direction, but its record says the investigation did not independently establish distribution rights or verify notices. Source notices are retained in the repository as described in [source rights and notices](corpus-pipeline.md#source-rights-and-notices); confirm the applicable rights and required accompanying materials before distribution. Epic closure does not certify this criterion.

Bundled corpus validation is build-time only. Do not add runtime schema/hash/compatibility revalidation as an acceptance requirement. Unknown stored preferences and ordinary asynchronous loading failures still follow their agreed recovery behavior.

## Maestro learner journeys

Evidence: [API 30 packaged acceptance](evidence/acceptance-api30/README.md), including the distinct first-install and persistence setups, offline network checks, reboot and logs.

Run on the production packaged build and the lean corpus produced from the full inventory. Use meaningful content assertions and appropriate waits; do not depend on arbitrary sleeps or duplicate every grammatical cell in UI tests. Behavior/data tests cover irregular, pronominal, defective/impersonal and alternative-form cases more thoroughly.

| Journey | Evidence required |
| --- | --- |
| Fresh offline browse and lookup | Clear app data; confirm defaults and frequency list; search, no matches and single inline expansion; opening another result closes the former. Confirm representative forms/glosses. |
| Global settings | Switch regional profile; select preset/custom/empty categories; confirm immediate global effects and explanatory empty state. Glosses are always shown, following the later settings simplification. |
| Dismissal and persistence | Close settings by Done, outside tap and Android Back. Save nondefault settings, then force-stop/relaunch without clearing data: settings survive; query and expanded entry reset. |
| Packaged offline cold use | Stop Metro, remove ADB reverse mappings and disable device networking. Confirm no active default network, launch and use lookup/settings. Repeat after force-stop and device reboot, recording offline state again. |

- [x] All four journeys pass on API 30 with logs, release identity and failure diagnostics.
- [x] First-install and persistence evidence use distinct state setup: clearing data is appropriate for defaults but must not erase the settings being tested for persistence.
- [x] Reboot evidence waits for the OS to boot and then records a fresh app launch. A Metro-served development bundle is not packaged-offline evidence.

## Presentation and accessibility

Evidence: [native interaction review](evidence/interaction-review/README.md). Detailed accessibility improvements remain tracked in `app-ynf`.

- [x] Controls have meaningful labels and expanded/collapsed state. Explicit grammatical headings work independently of colour, and grouped subject/form/gloss associations remain readable.
- [x] Long tables, loading/error/empty states and settings dismissal work at the target phone size.

Detailed TalkBack walkthroughs, hardware-keyboard focus, 48dp targets, 200% text scaling and formal contrast measurements are improvement goals rather than release gates. Record any evaluations and known limitations. This boundary does not remove the basic presentation requirements above.

## Physical Pixel 2 and performance review

Evidence: [physical Pixel 2 results](evidence/physical-pixel2/README.md) and [performance observations](evidence/physical-pixel2/performance-observations.md). The maintainer accepted the measured performance tradeoffs and, for the physical offline walkthrough, an exception to direct confirmation of no active default network before and after reboot; the manual report and screenshots do not independently establish Android routing state. Search and expansion timing bounds remain imprecise.

- [x] Install and run the production ARM64-capable release on a physical Google Pixel 2 running Android 11. Record model/OS/ABI and repeat the core packaged-offline journeys, force-stop/relaunch and reboot checks.
- [x] Measure cold launch to a usable list/search, search input to updated visible results, and entry tap to visible usable forms with the resulting corpus. Use repeated representative common/rare/pronominal cases and All modern tables. Record measurement method, sample count, individual results or distribution, and worst cases; distinguish cold loads from cached lookups.
- [x] Review goals: cold launch at most 3 seconds, search at most 150ms after input, entry expansion at most 300ms after tap. These are goals, with no 9/10 or 29/30 pass quota and no fixed sampling gate. Review observed behavior and tradeoffs with the maintainer before calling the release ready.
- [x] Report download/package and installed sizes, and observed memory use; no fixed size/memory ceiling is specified. Exclude installation and OS boot duration from app-launch timing.

Physical-device evidence is required before release readiness. Emulator/fixture timings cannot substitute for it. The detailed accessibility goals remain optional; performance results require review rather than automatic numerical rejection.

## Deferred store preparation

Store-specific AAB preparation, listing and privacy declarations, account setup, uploads and publication are beyond this installable offline build handoff. Recheck applicable requirements when that work is undertaken.

## Portfolio handoff

Evidence: [README](../README.md), the milestone records `app-5u1.1`–`app-5u1.6`, and the linked emulator, corpus, interaction and physical-device reports.

- [x] README links setup/build/test commands, architecture/module ownership, the glossary and decision index, corpus provenance/verification limitations, prototype and production evidence.
- [x] Evidence distinguishes fixture from production, emulator from physical hardware, development from packaged offline operation, and tested behavior from deferred work.
- [x] Each implementation milestone links its result, reproducible checks, known limitations and remaining issues. Local commits follow repository policy; pushes, remote sync and publication require explicit authorization.
