# Acceptance evidence checklist

Status: confirmed 18 November 2026. This checklist implements [Set specification acceptance, testing, and store-readiness boundaries](beads:app-vs7.9); that ticket holds the canonical decision. No production acceptance evidence exists yet. Record results and artifacts on the implementation milestone that performs each check, without using this file as a second task tracker.

## Implementation acceptance

Android 11/API 30 emulator evidence is sufficient for implementation acceptance. Record device image/profile, ABI, app/content versions, artifact hash, commands and results. A Pixel 2 emulator profile does not establish physical Pixel 2 behavior.

- [ ] Typecheck, appropriate lint, meaningful automated tests and release build succeed, with failures and any applicable explicit maintainer exceptions preserved.
- [ ] Behavior/interface tests cover search folding and frequency order; selection transitions; exact-alternative grouping with intact subject/meaning associations; filtering, empty selections and genuine absence; locale/fallback decisions; preference migration, stale IDs, unavailable languages and storage failures.
- [ ] Real bundled lookup and content assembly are tested separately from controlled adapters. Packaging choices are measured with the full corpus on Android 11.
- [ ] Full source and assembled-bundle validation checks schemas, IDs/references, intended inventory and required-cell coverage, source counts/ranking, catalogue/detail/content links and complete user-language availability.
- [ ] Included content is bound to both pinned checker approvals or applicable documented maintainer exceptions. Changed and affected cells are rechecked; omissions against intended coverage require explicit reduced-coverage approval. Failures remain distinguishable from ordinary approval.
- [ ] A release manifest binds source/content/schema versions, hashes, language availability and developer review records. Repackaging accepted saved artifacts is deterministic and needs no fresh LLM calls. Review records and developer tooling stay out of runtime imports/bundles.

Bundled corpus validation is build-time only. Do not add runtime schema/hash/compatibility revalidation as an acceptance requirement. Unknown stored preferences and ordinary asynchronous loading failures still follow their agreed recovery behavior.

## Maestro learner journeys

Run on the production packaged build and full accepted corpus. Use meaningful content assertions and appropriate waits; do not depend on arbitrary sleeps or duplicate every grammatical cell in UI tests. Behavior/data tests cover irregular, pronominal, defective/impersonal and alternative-form cases more thoroughly.

| Journey | Evidence required |
| --- | --- |
| Fresh offline browse and lookup | Clear app data; confirm defaults and frequency list; search, no matches and single inline expansion; opening another result closes the former. Confirm representative forms/glosses. |
| Global settings | Switch regional profile; select preset/custom/empty categories; toggle glosses; confirm immediate global effects and explanatory empty state. |
| Dismissal and persistence | Close settings by Done, outside tap and Android Back. Save nondefault settings, then force-stop/relaunch without clearing data: settings survive; query and expanded entry reset. |
| Packaged offline cold use | Stop Metro, remove ADB reverse mappings and disable device networking. Confirm no active default network, launch and use lookup/settings. Repeat after force-stop and device reboot, recording offline state again. |

- [ ] All four journeys pass on API 30 with logs, release identity and failure diagnostics.
- [ ] First-install and persistence evidence use distinct state setup: clearing data is appropriate for defaults but must not erase the settings being tested for persistence.
- [ ] Reboot evidence waits for the OS to boot and then records a fresh app launch. A Metro-served development bundle is not packaged-offline evidence.

## Presentation and accessibility

- [ ] Controls have meaningful labels and expanded/collapsed state. Explicit grammatical headings work independently of colour, and grouped subject/form/gloss associations remain readable.
- [ ] Long tables, loading/error/empty states and settings dismissal work at the target phone size.

Detailed TalkBack walkthroughs, hardware-keyboard focus, 48dp targets, 200% text scaling and formal contrast measurements are improvement goals rather than release gates. Record any evaluations and known limitations. This boundary does not remove the basic presentation requirements above.

## Physical Pixel 2 and performance review

- [ ] Install and run the production ARM64-capable release on a physical Google Pixel 2 running Android 11. Record model/OS/ABI and repeat the core packaged-offline journeys, force-stop/relaunch and reboot checks.
- [ ] Measure cold launch to a usable list/search, search input to updated visible results, and entry tap to visible usable forms with the full corpus. Use repeated representative common/rare/pronominal cases and All modern tables. Record measurement method, sample count, individual results or distribution, and worst cases; distinguish cold loads from cached lookups.
- [ ] Review goals: cold launch at most 3 seconds, search at most 150ms after input, entry expansion at most 300ms after tap. These are goals, with no 9/10 or 29/30 pass quota and no fixed sampling gate. Review observed behavior and tradeoffs with the maintainer before calling the release ready.
- [ ] Report download/package and installed sizes, and observed memory use; no fixed size/memory ceiling is specified. Exclude installation and OS boot duration from app-launch timing.

Physical-device evidence is required before release readiness. Emulator/fixture timings cannot substitute for it. The detailed accessibility goals remain optional; performance results require review rather than automatic numerical rejection.

## Future store preparation

Prepare the following during the release milestone; actual publication is deferred. Official requirements must be checked again when submission begins.

- [ ] Produce and inspect the release AAB and ARM64 delivery configuration; test the installed artifact. Record native dependency/page-size compatibility evidence, including a suitable 16 KB environment where applicable.
- [ ] Document production signing, upload-key protection and recovery responsibilities. Debug signing from the smoke fixture is not production signing evidence; no account or remote signing setup is required by this plan.
- [ ] Review dependency/security findings and release SDK behavior; document fixes and dispositions. Audit counts from the disposable template do not establish exploitability of the eventual app.
- [ ] Retain source attribution/license notices and document content provenance, corpus limitations, model verification and exceptions. The earlier permission investigation remains deferred as decided; no external permission request is introduced here.
- [ ] Prepare accurate draft privacy-policy and Data safety statements from the actual release, including SDK behavior. No ads/accounts/analytics/user-data collection or runtime network is intended. Local preferences and developer AI usage are described accurately.
- [ ] Prepare listing text, screenshots, category/support details, target-audience/content-rating and ads declarations. Describe offline use and actual supported coverage without claiming absolute lexical completeness.
- [ ] List deferred publisher actions: account/identity/device verification where applicable, production signing service configuration, public privacy-policy hosting/linking, account-dependent testing, uploads, submission and policy recheck. They are not prerequisites to specification completion.

Official reference set checked 18 November 2026:

| Topic | Primary reference and planning implication |
| --- | --- |
| Bundle and signing | [App bundles](https://developer.android.com/guide/app-bundle), [app signing](https://developer.android.com/studio/publish/app-signing): prepare the artifact and key-handling plan. |
| Native delivery | [64-bit support](https://developer.android.com/google/play/requirements/64-bit), [16 KB page sizes](https://developer.android.com/guide/practices/page-sizes): inspect real native dependencies and delivery rather than relying on the x86_64 fixture. |
| Target SDK | [Play target-API requirements](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en): the observed phone-app minimum for new apps/updates is API 36; recheck at submission. Minimum supported OS remains Android 11 independently of target SDK. |
| Privacy and declarations | [Prepare for review](https://support.google.com/googleplay/android-developer/answer/9859455?hl=en), [Data safety](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en): no-data apps still need accurate declarations and a privacy policy for eventual distribution. |
| Listing and testing | [Set up an app](https://support.google.com/googleplay/android-developer/answer/9859152?hl=en), [personal-account testing requirements](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en): applicable publishing/testing tasks depend on the eventual account. |

## Portfolio handoff

- [ ] README links setup/build/test commands, architecture/module ownership, the glossary and decision index, corpus provenance/verification limitations, prototype and production evidence.
- [ ] Evidence distinguishes fixture from production, emulator from physical hardware, development from packaged offline operation, and tested behavior from deferred work.
- [ ] Each implementation milestone links its result, reproducible checks, known limitations and remaining issues. Local commits follow repository policy; pushes, remote sync and publication require explicit authorization.
