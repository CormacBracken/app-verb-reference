# Physical Pixel 2: partial release evidence

On 19 December 2026 a physical Google Pixel 2 reported Android 11 and ABI list `arm64-v8a,armeabi-v7a,armeabi`. It was connected by Wi-Fi ADB, with both Wi-Fi and cellular networking active. The automated results below are **connected-device** results; the manual offline and reboot result is reported separately. The milestone remains open.

The tested package was `com.verbref.spanish` 0.1.0, version code 1, built from commit `6506b53aca6d0c2ffb71fde1b55e71c8aa6387a0`. The ARM64-only release APK was 38,079,640 bytes, SHA-256 `e1241f2b490152eece19f09c9d1d7525cf79f423dd9584871bbf5c63d114e015`. It uses the local debug signing key, not production signing. All 75 packaged `.vdata` resource hashes matched the generated corpus chunks. Installation reported `primaryCpuAbi=arm64-v8a`.

Reproduce the build with the local toolchain selected as described in [foundation](../../foundation.md):

```sh
NODE_ENV=production ./android/gradlew -p android :app:assembleRelease \
  -PreactNativeArchitectures=arm64-v8a --no-daemon --max-workers=2 --console=plain
adb -s "$DEVICE" install -r android/app/build/outputs/apk/release/app-release.apk
maestro --device "$DEVICE" test tooling/interaction-checklist.yaml
maestro --device "$DEVICE" test tooling/learner-settings.yaml
maestro --device "$DEVICE" test tooling/interaction-transitions.yaml
```

The [browse flow](browse.log) passed defaults, search, form display, collapse and no matches. The [settings flow](settings.log) passed settings dismissal, profile and category changes, force-stop/relaunch persistence, empty selection and recovery. The [transition flow](transitions.log) passed the All modern long table and switching entries. All three flows clear app state at the start; the persistence check does not clear it between stop and relaunch. `npm run check` passed typechecking, import lint, six JavaScript test files and 101 corpus tests. The release build succeeded.

The [same-query expansion switch attempt](expansion-switch-attempt.log) did not complete: after the search field was initially visible, Maestro could not find it to tap. Its captured hierarchy showed the Android keyguard, and the device subsequently reported `isKeyguardShowing=true`. This did not establish a pass or an app regression. After the phone was unlocked, the [retry](expansion-switch.log) passed: opening `deshacer` under the same query collapsed `hacer`.

The maintainer reports that, following the requested airplane-mode check on this installed APK, searching for and expanding `hacer` worked both before and after reboot. In a subsequent requested offline check covering All modern selection, search, expansion and a force-stop/relaunch, the maintainer reported that the app worked correctly. These are user-reported results: the response did not independently detail network state, each step or persistence, and those details were not captured over ADB.

A single `dumpsys meminfo` snapshot during settings showed total PSS 171,579 KiB and RSS 229,300 KiB. This is a point observation, not a peak, performance distribution or review. Three force-stopped Android activity starts using `adb shell am start -W -n com.verbref.spanish/.MainActivity` reported `TotalTime` 379, 202 and 189 ms. These are activity-start timings, not time to a usable list. A later exploratory timing run is described below. Android Settings reported app size 43.03 MB, user data 86.02 kB, cache 4.09 MB and total 47.21 MB after the connected-device flows; storage is a point-in-time observation.

[Exploratory performance observations](performance-observations.md) bound three force-stopped launches to a visible list at 0.74–0.97 seconds. A subsequent real-touch follow-up bounds three openings each of common, pronominal and rare entries; frame gaps make the search and expansion results inconclusive against their review goals. All modern was confirmed selected before the follow-up and the maintainer reported selecting it again for the offline check. The phone’s original timeout and touch-indicator settings were restored, and temporary device recordings were removed.

The maintainer accepted the measured performance, package size and memory tradeoffs for release, with the timing uncertainty described in the linked observations. Still required: fuller physical offline settings coverage and recorded offline network state around force-stop and reboot; representative repeated physical-device search timings also remain limited. The user chose to continue over Wi-Fi rather than connect USB; disabling Wi-Fi would sever the active ADB transport. Store-specific preparation is deferred by the later [acceptance checklist](../../acceptance.md).

Earlier Pixel 2 offline and performance evidence exists for a different APK, as described in [Android 11 observations](../../corpus-pipeline.md#android-11-observations). It does not establish those checks for this APK.
