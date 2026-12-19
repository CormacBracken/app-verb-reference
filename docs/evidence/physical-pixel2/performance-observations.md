# Pixel 2 exploratory performance observations

These observations use the release APK identified in [the physical-device evidence](README.md), while connected over Wi-Fi. All modern was selected by the setup flow and later confirmed selected in the settings hierarchy; European Spanish is the separate regional profile. Screen recording itself adds load. No formal performance review has been completed.

## Method and limitations

Android `screenrecord --bugreport` supplied a device-clock timestamp on each recorded frame. Frames were sampled at 10 per second. Shell `date` calls immediately before and after each `am start` or `input` command bracket the command, not the actual delivered input event. Consequently, these are conservative intervals or upper bounds, not exact interaction latencies. In particular, the `input` commands themselves took roughly 0.7–0.9 seconds to return, too imprecise to judge the 150 ms search or 300 ms expansion review goals. A populated initial list or the first visible conjugated form was used as the visual endpoint; later work should also check that the entire displayed table is usable.

## Force-stopped launches

Each run force-stopped the package and returned home before starting its activity. The app process was cold, but filesystem and OS caches were not cleared. The first sampled frame with the populated list followed the last frame without it; the interval below combines that frame uncertainty with the command bracket and is rounded outward.

| Run | Start command bracket (device time) | Last frame without / first frame with list | Time to visible list, bounded |
| --- | --- | --- | --- |
| 1 | 21:54:46.493–46.571 | 21:54:47.362 / 47.463 | 0.79–0.97 s |
| 2 | 21:54:51.463–51.531 | 21:54:52.271 / 52.371 | 0.74–0.91 s |
| 3 | 21:54:56.439–56.486 | 21:54:57.265 / 57.365 | 0.77–0.93 s |

The worst observed upper bound was 0.97 s. This does not measure installation-first startup or prove search interaction readiness independently.

## Search and expansion

With `hacer` in the focused search field, adding and deleting `q` twice produced, respectively, the no-matches state and the matching list twice. The four first observed updated-result frames occurred within 0.6, 0.5, 0.5, and 0.6 seconds of the corresponding *start of the shell input command*, rounded upward. Actual input-to-results latency is somewhere between zero and those bounds; these are not exact measurements or evidence of meeting the 150 ms goal. Only this query was timed.

For `contrahacer`, the first observed expansion and two subsequent reopenings produced visible forms. Their first observed form frames occurred within 0.8, 0.8, and 0.9 seconds respectively of the start of the corresponding input command, rounded upward. The first run's cache state is unknown; the next two are same-entry reopenings with no intervening entry loads, so the application's four-chunk in-process cache should contain that entry's chunk. These broad upper bounds cannot establish whether the 300 ms goal is met. Other exploratory recordings captured `hacer` and `debatirse`, but lacked timing brackets suitable for comparison.

The temporary screen recordings were deleted from the phone; the raw video frames were not retained as repository evidence. The phone's original 120,000 ms screen timeout and disabled touch indicator were restored.
