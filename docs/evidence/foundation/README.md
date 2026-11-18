# Foundation verification — 18 November 2026

Completed for **Establish the app foundation, module contracts, and representative fixture**. This is the new `com.verbref.spanish` app scaffold, version 0.1.0, with handwritten unverified `fixture-1` content. It is separate from the historical toolchain harness. See [architecture and reproduction](../../foundation.md).

| Check | Result | Evidence |
| --- | --- | --- |
| Clean cached installation | Pass, 462 packages | [npm ci](npm-ci.log), [versions](javascript-versions.txt), committed lockfile |
| Strict TypeScript | Pass | [checks](check.log) |
| Module import lint | Pass; pure modules do not import platform/UI/tooling code | [checks](check.log), `tooling/check-imports.mjs` |
| Interface tests | 10 passed | [TAP output](check.log), `tests/foundation.test.ts` |
| Expo dependency compatibility | Installed SDK map reports up to date; online version endpoint unavailable | [Expo check](expo-check.log) |
| Android generation | Pass, with documented template warnings | [prebuild](prebuild.log) |
| Android JS/Hermes export | Pass, 608 modules, approximately 1.5 MB fixture bundle | [bundle](bundle-final.log) |
| Native development APK | Pass, 5m 23s, 446 tasks | [build](build-debug-final.log), [APK metadata](apk-metadata.txt), [APK hash](apk-sha256.txt) |
| API 30 install/launch and native fixture smoke | Pass, complete Maestro flow exited 0 | [install](install.log), [passing flow](maestro-pass.log), [Maestro artifacts](maestro-pass/), [foreground activity](runtime-activity.txt), [screenshot](fixture-screen.png) |

Tests exercise real bundled lookup/content assembly, required fixture uses, frequency-order preservation/search folding, selection, complete-alternative grouping and retained meanings, genuine absence versus missing content/load failures, empty selections/relaunch, stale/unsupported preference recovery, unavailable language fallback, device-locale matching, save failures, and stale asynchronous completion. They run without React Native or UI dependencies.

The passing native flow opens the development client, checks the fixture notice, expands hablar, checks headings/forms/shared glosses, searches for llover, checks that hablar disappears, expands llover by its stable control ID, and checks llueve, its English alternatives and the grammatical-absence explanation. [The retained flow](../../../tooling/foundation-smoke.yaml) is executable. After a debug APK installation and local Metro startup, reproduce with:

```bash
adb reverse tcp:8081 tcp:8081
adb shell am force-stop com.verbref.spanish
maestro test tooling/foundation-smoke.yaml --test-output-dir /tmp/verb-reference-smoke
```

Emulator: existing `verb_reference_api30` Pixel 2 hardware profile, Android 11/API 30 Google APIs image, x86_64, 1080×1920 at 420 dpi. [Recorded properties](emulator-target.txt), [display](display.txt), [ADB identity](adb-devices.txt), and [boot completion](boot-completed.txt). The reported Android product model is `sdk_gphone_x86_64`; this is not physical Pixel 2 evidence.

APK: `com.verbref.spanish`, versionCode 1/versionName 0.1.0, x86_64 native build, generated min SDK 24 / target SDK 36 / compile SDK 37. SHA-256: `0ee3529cb35d1909896c3acb7ea5fd963223174e19490c99da55709dc2666f5b`. The debug APK needs Metro; this verifies development launch and fixture composition, not packaged offline use or release signing. Source fixture/lockfile hashes are in [source identities](source-sha256.txt). Generated native files/APKs and installed tools are not committed.

[Dependency findings and dispositions](dependency-review.md) record three moderate current npm findings in one minimatch/fingerprint/Expo chain, with no broad breaking fix. The debug template declares development permissions including network/overlay/storage; release manifest hardening and SDK/privacy review remain in release preparation. No full corpus, generation/checker run, runtime schema/hash validation or paid model call was introduced. The native device adapter remains explicitly session-only; controlled interface tests establish the persistence seam, while native persistence/settings are later work.

## Failed attempts and limits

- [Sandbox Gradle attempt](build-debug.log) failed before compilation because Gradle could not create its local socket. Native execution ran on the host, which exposes KVM and Android tooling; sandbox limitations are not host limitations.
- [Initial JS export](bundle.log) rejected dynamic JSON import attributes supported by Node but unsupported by Metro. Tiny on-demand TypeScript loaders now use static JSON imports; the successful export and native lookup demonstrate the correction.
- A clean dependency reinstall was mistakenly started while Gradle/Metro still used `node_modules`, causing [native](build-debug-host.log) and [bundle](bundle-retry.log) missing-module failures. Installation completed before subsequent checks/builds. These failures are not counted as passes.
- The [first native flow](maestro.log) passed hablar assertions but tapped the search field containing “llover” instead of the result. Its [trace](maestro/) confirms the selector ambiguity. Distinct search/entry test IDs fixed the flow.
- The [second native attempt](maestro-final.log) timed out at startup while Metro compiled for 104 seconds under memory contention. The [Metro log](metro-final.log) records that build. Stopping the idle Gradle daemon freed memory, and a fresh app launch with completed Metro compilation passed the whole flow. The flow allows 120 seconds for development bootstrap. These observations are not release launch-performance measurements.

No physical-device, ARM64, complete-corpus, native-persistence, full learner UI, accessibility or release/offline acceptance is claimed. Later milestones retain those obligations. Metro, the test emulator and the idle Gradle daemon were stopped after verification, and the development ADB reverse mapping was removed. Local commits are authorized by AGENTS.md; no push, remote sync or publication was performed.
