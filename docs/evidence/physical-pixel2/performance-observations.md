# Pixel 2 exploratory performance observations

These observations use the release APK identified in [the physical-device evidence](README.md), while connected over Wi-Fi. All modern was selected by the setup flow and later confirmed selected in the settings hierarchy; European Spanish is the separate regional profile. Screen recording itself adds load. The maintainer accepted the observed timing, package size and memory tradeoffs for release after reviewing the limitations described here. This acceptance does not turn uncertain bounds into precise measurements.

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

## Real-touch follow-up

After the exploratory run, the maintainer performed real touches while Android recorded the screen and `getevent -lt` recorded touchscreen releases. The All modern preset had been selected and confirmed earlier, and the maintainer reported selecting it again in the offline check before this follow-up. A small temporary native program read `CLOCK_REALTIME` and `CLOCK_MONOTONIC` together to align touch timestamps with the video wall clock; its calibration was taken after the recordings while the device remained awake. The clock reading does not independently prove there was no intervening suspension. Frames were sampled at 10 Hz, but the source recording had larger gaps between some consecutive visual frames. Consequently, the last sampled frame without the new content and the first with it bound the transition; the first-frame delay is an upper bound, not an exact latency. The screen-recording workload itself may affect timings.

Each interval below runs from finger release to the visible first conjugated form, bounded by the surrounding sampled frames. Entries were reopened within the same process, without other entry loads between openings; later openings should use the existing four-chunk in-process cache. The first opening's cache state is unknown, and none is claimed as a cold chunk load.

| Entry | First observed | Reopen 1 | Reopen 2 |
| --- | --- | --- | --- |
| `hacer` | 212–523 ms | 202–605 ms | 216–488 ms |
| `debatirse` | 205–552 ms | 209–543 ms | 199–497 ms |
| `contrahacer` | 197–547 ms | 226–529 ms | 204–508 ms |

The widest observed upper bound was 605 ms. Every interval overlaps the 300 ms review goal, so these captures do not establish whether the actual transition met or exceeded that goal. The recorded endpoint is the first visible form, not a check of every form in the table.

While the maintainer typed `debatirse`, three consecutive visible result changes were also bounded against the corresponding touchscreen releases: typing `d` gave 166–263 ms, `b` gave 54–205 ms, and `a` gave 74–209 ms. The next `e` touch occurred before the `d` result first appeared, so that observation overlaps subsequent input. The widest upper bound was 263 ms. These are three changes during one query, not representative repeated search trials across all three verbs; their intervals overlap or exceed the 150 ms goal and do not establish exact latencies. The temporary clock tool, touch logs and recordings were removed from the device, and its original screen timeout and touch-indicator settings were restored.

Further inspection of the same recordings found additional real-touch search changes: while entering `hacer`, the first result change after `h` was bounded at 63–254 ms; while entering `contrahacer`, changes after `c`, `o`, a mistyped `a` yielding no matches, and `h` were bounded at 148–265, 195–279, 45–196, and 32–182 ms, respectively. The `c` observation overlaps the subsequent `o` touch. These are distinct changes within one entry of each query, not repeated independent full-query searches. The largest upper bound across all these search observations was 279 ms. After reviewing the supplemental 279 ms upper bound, the maintainer confirmed acceptance of the same tradeoff.
