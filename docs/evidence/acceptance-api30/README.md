# API 30 packaged-app acceptance

The emulator profile was `verb_reference_api30`, Android 11 / API 30, x86_64. The app ID was `com.verbref.spanish`, version 0.1.0 (version code 1). The APK's SHA-256 is recorded in [apk-sha256.txt](apk-sha256.txt); it was signed by the local Android debug key. This emulator-only build is not the ARM64 physical-device build or a store-signed artifact.

The full assembled bundle passed `validate_lean_bundle` ([log](bundle-validation.log)). Its 75 chunk hashes matched exactly the 75 `.vdata` resources in the APK ([result](apk-corpus.txt)). The Python corpus suite passed 101 tests ([log](corpus-tests.log)); TypeScript, import lint, and all six JavaScript test files passed. The release build passed ([log](release-build.log)).

The first incremental APK contained four stale generated corpus resources, even though all current chunks were present. It was not used for final acceptance. To reproduce the clean release build from the app root, set the local Android/Java/Node environment, then run:

```sh
npm run prepare:corpus
rm -rf android/app/build/generated/res/react/release
NODE_ENV=production ./android/gradlew -p android :app:assembleRelease \
  -PreactNativeArchitectures=x86_64 --no-daemon --max-workers=2
```

Remove only the disposable generated release resource directory before rebuilding. Compare the multiset of SHA-256 hashes for `src/linguistic/production/chunks/*.vdata` with the APK's `.vdata` resources to catch stale or missing chunks. Release signing and ARM64 support are addressed separately for the physical-device milestone.

## Emulator journeys

All final journeys below used the APK identified above. The existing interaction flows each clear app data for their own first-run setup. The settings flow then force-stops and relaunches without clearing data to check persistence, query reset and collapsed entries.

- [Browse, search, no matches and expansion](browse.log): passed.
- [Long table and switching expanded entries](transitions.log): passed. The [same-query switch check](expansion-switch.log) separately verifies that opening `deshacer` collapses `hacer` without changing the query.
- [Profiles, categories, dismissals, persistence and empty selection](settings.log): passed. A [targeted check](category-persistence.log) confirmed that a disabled present tense remains disabled after relaunch while the preterite remains visible. Glosses are always visible under the later settings decision; the obsolete gloss-toggle criterion does not apply.
- [Offline initial launch](offline-initial.log): passed after force-stop. This initial flow selected the existing Latin American profile; the subsequent flow strengthened this by switching both ways.
- [Offline after another force-stop](offline-force-stop.log): passed lookup and European-to-Latin-American profile changes.
- [Offline after reboot](offline-reboot.log): passed the same lookup and profile changes after Android reported boot completion.

[Network evidence before](offline-before.txt) and [after reboot](offline-reboot.txt) records airplane mode enabled, no active default network, an empty `adb reverse --list`, and no listener on host port 8081. The emulator was already offline before the runs. The reboot check waited for `sys.boot_completed=1` before launching the app. No Metro-served development bundle was used. Reproduce the final offline flow with `maestro --device emulator-5554 test tooling/packaged-offline-lookup.yaml` after force-stop or reboot and the same offline-state checks; it deliberately does not clear saved app data.

The corpus coverage report for this bundle records 10,278 included entries from 10,291 inventory entries, with nine reviewed exclusions and four without displayable forms. Physical Pixel 2 testing, ARM64 packaging, performance review and store preparation remain separate work.

The [initial UI hierarchy](frequency-hierarchy.xml) showed the first eight catalogue identities in frequency order ([comparison](frequency-order.txt)). Reproduce by running `maestro --device emulator-5554 test tooling/frequency-start.yaml`, then capturing `adb -s emulator-5554 exec-out uiautomator dump /dev/tty` and comparing the displayed `entry-es:` IDs in hierarchy order with the start of `src/linguistic/production/catalogue.json`.
