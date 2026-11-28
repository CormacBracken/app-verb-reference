# Interaction checklist review

Reviewed 28 November 2026 against app-5u1.4. The retained API 30 logs below are historical runs, made before the whitespace fix; they do not verify the current build. Their artifact identity and exact commands were not recorded here. The settings and empty-selection logs were recovered from `/tmp` and retained to avoid relying on temporary files. The fixture smoke is development-fixture evidence, not production acceptance.

| Ticket criterion | Recorded evidence and limits |
| --- | --- |
| Search and no matches | [Fixture smoke](../foundation/maestro-pass.log) searches for llover and opens it; [settings run](verb-corrected-journey.log) searches for hacer. Neither asserts a no-matches message. The whitespace regression is covered by an application test, not a native run. |
| Replacement and collapse of expansion | Fixture smoke changes the query after opening hablar and opens llover; it does not assert replacement while both entries are visible or tap-to-collapse. |
| Long tables | Settings run scrolls expanded hacer from hago to hice and back. It does not establish a complete All modern table walkthrough. |
| Regional changes | Settings run checks European haces versus Rioplatense hacés on an expanded entry. |
| Presets, custom and empty selection | Settings run checks preset and category control states. [Empty-selection run](verb-empty.log) clears categories, searches and expands hacer, and restores a preset. |
| Gloss visibility and immediate global settings | Settings run checks gloss lines and category/profile changes on an expanded entry after outside dismissal, without Done. |
| Done, outside and Android Back dismissal | Settings run exercises all three. |
| Preference restoration and transient reset | Settings run relaunches and checks profile, custom categories and gloss controls, as well as the default list and absence of hago. It does not explicitly assert the search field is empty or expanded accessibility state is collapsed. |
| Labels, expansion state, headings and subject/form/gloss associations | Fixture smoke asserts a heading, form and glosses; settings run checks selected controls. The logs do not verify accessible expansion state or readability of all subject/form/gloss associations. Source inspection shows labelled controls, expansion state and explicit heading roles, but is not a native accessibility walkthrough. |
| Shared user-language behavior | No native language-switching run was found. Application tests cover language resolution and fallback; the current build offers English. |
| Detailed TalkBack, hardware keyboard, 48dp targets and 200% scaling | No recorded walkthrough found. These remain improvement goals, not release blockers. |

The durable [learner-settings flow](../../../tooling/learner-settings.yaml) includes both settings and empty-selection scenarios, but these historical logs are separate runs and do not establish that the complete current flow passed. The ticket remains open for the missing interaction evidence; integrated production and offline acceptance is tracked separately in app-5u1.5.
