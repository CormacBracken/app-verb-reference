# Interaction checklist review

Reviewed against app-5u1.4 with the native Android 11 (API 30) Pixel 2 emulator. The current runs used the production corpus and an x86_64 release preview built from source revision `cdfa1c0816646ba2893df43e570054a88161d75e` (the additional changes in this review are tests and Maestro flows). APK SHA-256: `3022ff0da6487096cbbddbfcb2766edfcb382308944a0417fc79ba8a73228434`. Production manifest SHA-256: `b928013f02820837ba7cd13eb4f28cb57e5ef8d49edaf5fd5d19d3234b797626`. This preview was built without release minification; packaged offline release acceptance is separately tracked by app-5u1.5.

The retained Maestro logs were produced by `maestro test --device emulator-5554 --no-ansi` with the respective flows `tooling/interaction-checklist.yaml`, `tooling/learner-settings.yaml`, and `tooling/interaction-transitions.yaml`. Each starts with cleared emulator app data. Type checking, lint, and the foundation, presentation, settings modal, empty-selection and production tests passed. The previous [settings](verb-corrected-journey.log) and [empty-selection](verb-empty.log) logs are historical and predate the whitespace fix.

| Acceptance criterion | Evidence |
| --- | --- |
| Search and no matches | [Search run](current-search.log) enters `hacer `, opens the result, collapses it, checks the no-match message and clears the query. The foundation test explicitly checks surrounding whitespace. |
| Replacement and collapse | Search run checks tap-to-collapse. The foundation test checks replacement of one expanded fixture entry by another. The [transitions run](current-transitions.log) opens another matching verb and verifies the first is collapsed on return. |
| Long tables | Settings run scrolls between present and preterite. The transitions run reaches the final compound gerund in the All modern preset; [a screenshot](current-long-table.png) records the table near its end. |
| Regions, presets, Custom and empty selection | [Settings run](current-settings.log) checks both profiles, preset and category states, an empty selection and restoration. |
| Glosses and immediate global settings | Settings run checks an English gloss, changing the active category and switching between European `haces` and Latin American `hacés` on the expanded entry without Done. |
| Dismissal | Settings run exercises Done, outside tap and Android Back. |
| Restoration and transient reset | Settings run relaunches and checks the saved profile and categories, the default first entry and absence of the previously expanded form. These are behavioral indicators; it does not explicitly inspect the empty input value or Android accessibility expansion state. |
| Labels, expansion state, headings, subject/form/gloss | Native runs assert a heading, subject, form and gloss, and selected/checked control states. Source inspection confirms labelled controls, explicit heading roles and an expansion accessibility state; a screen-reader walkthrough was not performed. |
| Shared user-language behavior | This release uses English; application tests cover language resolution and fallback. A native language switch is not offered under the initial-release decision. |
| Detailed TalkBack, hardware keyboard, 48dp targets and 200% scaling | No detailed walkthrough was performed; tracked as non-blocking improvement task `app-ynf`. |

The first transitions attempt reached the final compound gerund but failed to find the next entry because its return scroll targeted the pinned search field. The retained successful run uses the list entry as the scroll target.
