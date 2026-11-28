# App foundation

The Expo entry point composes four logical runtime modules. The app now uses a full-inventory lean development corpus with preserved, glossed and source-form-only entries. The original unverified two-entry fixture remains a test input; neither the foundation nor the lean corpus establishes a full linguistic review, exhaustive linguistic completeness or release acceptance.

| Module | Public interface | Dependencies and ownership |
| --- | --- | --- |
| Linguistic data | `LinguisticData`, `BuildDefinition`, catalogue and asynchronous `loadEntry` in `src/linguistic` | No platform/application/UI imports. Owns stable IDs, target-language forms and separate user-language content. |
| Application behavior | `createApplication`, snapshots/actions/subscriptions, injected `DeviceAdapter` in `src/application` | Depends on linguistic contracts and localized text. Owns search, selection, derived groups, preferences and whole-app language choice. No React or native imports. |
| Localized text | `LocalizedText.get` in `src/text` | Owns interface text and translated headings, independent of linguistic glosses. English only. |
| Native UI | `ReferenceScreen` in `src/ui` | Renders state and dispatches actions. Owns layout, settings modal, touch controls, subject/form/gloss presentation and loading/error display. |

Settings open from a labelled cog control into an accessible modal. The active regional profile appears below search. Done, an outside tap and Android Back dismiss the modal without reverting changes; each control continues to save through the application's versioned preference record. The chosen preset is stored explicitly: Common learner and All modern taps select their named preset, while Custom and individual category changes select Custom even when the categories match a named preset. Glosses are always shown when available, including for users whose older preferences hid them. `tooling/learner-settings.yaml` is the durable Maestro flow for dismissal, control-state assertions and relaunch persistence.

`App.tsx` is the composition point. `src/device/session.ts` supplies the device adapter. Its locale discovery uses `Intl`; its preference reader returns first-install state only when no saved preferences file exists, while other read failures follow the normal reset notice. Writes persist the versioned record, and write failures retain session state with an explicit notice. Controlled test adapters exercise persistence/relaunch and failures through the same interface.

Developer tools remain in `tooling/`, outside runtime imports. `npm run lint` checks module dependency directions, including static and dynamic imports, and rejects platform dependencies in pure modules. It is an architectural lint, not a general style linter. TypeScript enforces strict contracts. Production generation and validation run before packaging; see the offline asset workflow below.

## Contract invariants

IDs are opaque language-scoped strings, never computed from labels, frequency, search folding or form spelling. Catalogue order is authoritative. The versioned build definition owns ordered categories, required grammatical uses, optional profiles, subject identities, presets and complete user-language availability. Versioned detail and content artifacts join through entry/cell IDs. The fixture's source pointers explicitly identify handwritten data and are not CORPES records or model approvals.

Lookup is asynchronous and offline. Catalogue/build data load first; detail and English content load on demand through explicit bundled imports. Missing IDs or loading failures reject; genuine grammatical absence is an explicit cell realization with its own explanation. Runtime trusts packaged data, with no schema/hash validation. Production packaging measurements and release manifests belong to the corpus/lookup milestones.

Application behavior preserves catalogue ordering during case/accent/ñ-insensitive substring search and keeps an expanded entry through query edits while it still matches. Only one entry expands; a late lookup cannot replace a newer action. Grouping uses exact complete alternative lists within category and selected profile, preserves source cells and distinct meanings, and keeps grammatical absence separate. Source cells and content remain unchanged.

Preferences use one version-1 target-language-scoped record with exact category IDs, an explicit preset selection, profile and device/explicit language mode. The legacy gloss-visibility field is retained for compatibility but no longer controls display. Legacy records without the preset field infer it from their categories; empty selections survive recovery. Stale IDs are pruned, unavailable profiles default, unsupported/unreadable records reset, and unavailable explicit languages become persisted English. Version 1 remains the supported format; the preset field is a backward-compatible extension inferred when absent. Writes are serialized; failures retain session state with notice. Transient search/expansion are never stored. The interface exposes profile, preset and individual category controls.

## Fixture limits

`hablar` and impersonal weather-sense `llover` cover shared forms, separate subject meanings, alternative imperfect subjunctives, a subjectless infinitive, and grammatical absence. They intentionally contain only a small subset of Spanish uses and categories. Regional profile IDs are present to establish the contract; these fixture uses do not demonstrate European/Rioplatense differences. Ordering is illustrative. None of the linguistic content has passed the required two-model checks and none may be represented as the production corpus.

Interface tests exercise composition and real bundled content assembly with controlled device/data adapters. Native smoke evidence verifies only this foundation, not full-corpus acceptance, persistent native settings, physical Pixel 2 behavior or store readiness.

## Reproduce

Use Node 22.23.2 (the verified baseline) or a later compatible version, npm, JDK 17 and the Android SDK described in [the toolchain instructions](../toolchain-smoke/README.md). On this workstation, source `/home/cormac/Projects/verb-reference/toolchain-smoke/env.sh` to select the installed tools; this path is local setup, not a repository dependency.

```bash
npm ci
npm run check
npx expo install --check
npx expo prebuild --platform android --no-install
cd android
./gradlew assembleDebug -PreactNativeArchitectures=x86_64 --max-workers=2 --console=plain
cd ..
npm start -- --offline
```

Generated native projects, dependencies, Metro state and build outputs are ignored. For an ARM64 device, choose `arm64-v8a` instead of the emulator's `x86_64`. The project package is `com.verbref.spanish`, separate from the disposable smoke harness. Native generation retains the verified template's SDK defaults; the acceptance floor is Android 11/API 30. Use an API 30 AVD, install `android/app/build/outputs/apk/debug/app-debug.apk`, reverse port 8081 and open the development-client URL. The retained foundation smoke flow and evidence report give exact commands and assertions.

Android prebuild also applies `plugins/withCorpusNotices.cjs`, which copies the four tracked corpus notices into `android/app/src/main/assets/notices` so Gradle packages them in the APK without manual asset copies.

`npm test` executes the TypeScript test file directly with Node's native strip-types support and `node:test`; assertion failures produce a nonzero exit code. This avoids child-process test isolation, which can hide individual test output in restricted shells. It does not require React Native or Metro.

## Offline production assets

Canonical production content lives in `corpus/production/lexicon.json`,
`rules.json`, `templates.json`, the pinned `corpus/inventory.json`,
`corpus/requirements.json`, `corpus/lean/full.json` and
`corpus/lean/form-only.json`. Source assignments, source evidence and retained
historical artifacts are not per-entry packaging gates for the lean corpus. The
tracked per-entry review receipts and approval resolutions have been retired.

The current lean manifest includes all 10,291 inventory candidates, covering
2,442,530 included cells: 18 preserved entries, 2,982 entries with English
glosses (including five representative generated entries), 4,125 exact
source-form-only entries and 3,188 inferred-gap entries. Source-form-only entries
are not uniformly empty-gloss: 2,990 carry source-derived short meanings where
available, and four have English form glosses. Partial entries are valid, with
47,586 established absences packaged. The source-form-only and inferred-gap
paths never invent an absence or unsupported meaning. This is broad
source-supported coverage, not exhaustive linguistic completeness or release
authorization.

`npm run prepare:corpus` rebuilds from those saved inputs with no provider calls,
source archives or historical temporary files. It writes resumable disposable
work to `corpus/work/offline-build` and validated app assets to
`src/linguistic/production`. Neither expanded directory is canonical or committed.
The older `corpus/production/output` expansion is also disposable; its historical
report and states are retained in Git history. Do not edit generated assets.

`npm start`, `npm run android`, `npm test`, `npm run typecheck` and
`npm run bundle:android` prepare their assets automatically. Metro configuration
also prepares them for direct Expo/native release invocation. Preparation checks
canonical inputs, original evidence and all artifact hashes before reusing current
assets. Changed or damaged assets regenerate. Preparation writes and validates the
complete bundle in a staging directory before publishing it. On a handled validation
or publication failure, the existing asset directory is preserved; if it was already
moved aside for the swap, it is restored. This is not crash recovery: an interrupted
process can leave staging or backup directories that require manual reconciliation.
Packaging replaces the whole directory, removing obsolete entries. Preserved content remains
strictly pinned; other included lean entries are generated from the saved lexicon or
deterministic source forms. Full inventory coverage does not turn this development
corpus into a release.

To regenerate the lean inputs before preparation:

```bash
python -m tooling.production.lean_forms
python -c "from tooling.production.lean import build_full_manifest; build_full_manifest()"
python -m tooling.production.prepare
```

The first command requires the exact local Kaikki archive at
`corpus/lexicon/sources/kaikki-Spanish.jsonl.gz`. It is not committed;
`corpus/production/sources.json` pins its SHA-256, but the original retrieval
date, dump revision and extractor revision were not retained, so the current
kaikki.org extract is not a verified substitute. On a clean checkout without the
exact archive, regeneration stops before rewriting `corpus/lean/form-only.json`.
Keep the committed lean outputs and see the
[acquisition and verification steps](corpus-pipeline.md#packaging).

Generated JavaScript bundler adapters embed validated serialized JSON for offline
packaging and dynamically import individual verb modules. Loading decodes one
precomputed record with `JSON.parse`; linguistic expansion stays at build time.
Opaque payload strings also keep the native bytecode compiler from treating every
cell as object-construction code. Paired declarations
expose only `LoadedVerbRecord`, `BuildDefinition` and `CatalogueEntry` to TypeScript.
The build validates payloads before this trusted boundary; runtime adds no schema
validator, filesystem reads or linguistic expansion. Avoid importing generated
JSON or JavaScript payload modules directly from TypeScript.

After preparation, `python -m tooling.production.check_scale` checks strict
TypeScript compilation at 10,291 synthetic entries in a disposable isolated project
with the default Node heap. These fixtures carry no production approval.
