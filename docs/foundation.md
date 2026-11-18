# App foundation

The Expo entry point composes four logical runtime modules. This milestone ships an explicitly unverified, two-entry development fixture. It establishes contracts and native integration, not corpus acceptance or the final learner interface.

| Module | Public interface | Dependencies and ownership |
| --- | --- | --- |
| Linguistic data | `LinguisticData`, `BuildDefinition`, catalogue and asynchronous `loadEntry` in `src/linguistic` | No platform/application/UI imports. Owns stable IDs, target-language forms and separate user-language content. |
| Application behavior | `createApplication`, snapshots/actions/subscriptions, injected `DeviceAdapter` in `src/application` | Depends on linguistic contracts and localized text. Owns search, selection, derived groups, preferences and whole-app language choice. No React or native imports. |
| Localized text | `LocalizedText.get` in `src/text` | Owns interface text and translated headings, independent of linguistic glosses. English only. |
| Native UI | `ReferenceScreen` in `src/ui` | Renders state and dispatches actions. Owns layout, touch controls, subject/form/gloss presentation and loading/error display. |

`App.tsx` is the composition point. `src/device/session.ts` supplies the initial device adapter. Its locale discovery uses `Intl`; its preference reader returns first-install state, and writes reject with an explicit session-only notice. The later native interface/settings milestone replaces it with persistent platform storage. Controlled test adapters already exercise persistence/relaunch and failures through the same interface.

Developer tools remain in `tooling/`, outside runtime imports. `npm run lint` checks module dependency directions, including static and dynamic imports, and rejects platform dependencies in pure modules. It is an architectural lint, not a general style linter. TypeScript enforces strict contracts. There is no production generation or validation pipeline in this milestone.

## Contract invariants

IDs are opaque language-scoped strings, never computed from labels, frequency, search folding or form spelling. Catalogue order is authoritative. The versioned build definition owns ordered categories, required grammatical uses, optional profiles, subject identities, presets and complete user-language availability. Versioned detail and content artifacts join through entry/cell IDs. The fixture's source pointers explicitly identify handwritten data and are not CORPES records or model approvals.

Lookup is asynchronous and offline. Catalogue/build data load first; detail and English content load on demand through explicit bundled imports. Missing IDs or loading failures reject; genuine grammatical absence is an explicit cell realization with its own explanation. Runtime trusts packaged data, with no schema/hash validation. Production packaging measurements and release manifests belong to the corpus/lookup milestones.

Application behavior preserves catalogue ordering during case/accent/ñ-insensitive substring search and keeps an expanded entry through query edits while it still matches. Only one entry expands; a late lookup cannot replace a newer action. Grouping uses exact complete alternative lists within category and selected profile, preserves source cells and distinct meanings, and keeps grammatical absence separate. Source cells and content remain unchanged.

Preferences use one version-1 target-language-scoped record with exact category IDs, profile, gloss visibility and device/explicit language mode. Empty selections survive recovery; stale IDs are pruned, unavailable profiles default, unsupported/unreadable records reset, and unavailable explicit languages become persisted English. Version 1 is the first supported format; there are no historical migrations yet. Writes are serialized; failures retain session state with notice. Transient search/expansion are never stored. No settings editor or migration from an invented legacy format is added here.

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

`npm test` executes the TypeScript test file directly with Node's native strip-types support and `node:test`; assertion failures produce a nonzero exit code. This avoids child-process test isolation, which can hide individual test output in restricted shells. It does not require React Native or Metro.
