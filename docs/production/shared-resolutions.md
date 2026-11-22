# Shared construction resolutions

Use this workflow for recurring stative-progressive or required-object/complement defects with an evidenced common cause. Other construction classes use the same contract. Similar wording is insufficient to group entries. Unknown membership stays held.

1. Inspect recorded disputes with `python -m tooling.production.resolutions groups corpus/production`. This groups explicit `construction` metadata only. For older verdicts, inspect their saved evidence and record the demonstrated construction dependency in a new resolution; retain the verdict unchanged.
2. Save a version-1 definition through `python -m tooling.production.resolutions save corpus/production --definition DEFINITION.json`. Include `id`, `construction`, `correction`, `dependencies` (input-unit hashes), bound `sourceEvidence`, positive and boundary `cases`, and explicit `members`. For each source item supply `{"snapshot": FULL_DICTIONARY_EVIDENCE, "lemma": "…", "senseIds": ["…"]}`. Saving verifies the full snapshot against the pinned dictionary, then stores `sourceRef`, `sourceHash` and `archiveHash` in its place. An empty sense list retains the complete headword evidence. Review packets materialize shared snapshots once. Missing or changed snapshots prevent readiness. A resolution is a proposal until independently reviewed.
3. Independently review the correction, evidence and positive/boundary scope in a fresh context. Save the standard account review artifact with a decision for `resolution:ID`, bound to the saved `resolutionHash`. Use the existing preflight interface. This judgment covers the shared correction.
4. Establish each member's scope and independently review its actual lexical decision. Membership and entry approval are separate requirements. Prepare fresh compact entry reviews through the existing interface; their request supplies the shared correction once, with per-entry references. Prior verdicts, generator reasoning and original dispute explanations stay outside reviewer requests. Disputed entries remain assigned to targeted Terra review; Sol assignments remain pending unless reassigned.
5. Rebuild through the existing production runner. Completion requires a current shared approval, established membership and a current per-entry approval referencing that resolution. Every named original dispute must exist, and every remaining dispute continues to hold the entry. Inspect `resolutionHolds`, `disputes` and `resolvedDisputes` in the entry's readiness report. Original judgments remain in their files.

## Definition and binding

A member contains:

- `entry_id` and current lexical `inputHash`.
- `originalDisputes`: hashes of original review decisions, computed with `decision_hash` from `tooling.production.resolutions`. Hash the saved decision including its evidence and any construction metadata, excluding the runner's added `artifact` and `reviewer` fields. An empty list cannot erase an existing dispute.
- `evidence`: exact `source:N` references into the definition's `sourceEvidence` array.
- `membership`: `{"kind":"reviewed"}`, `{"kind":"unknown"}`, `{"kind":"boundary"}`, or a deterministic property check `{"kind":"property","path":[...],"equals":VALUE}`.

Use property membership only for explicit structured lexical facts (`pronominal`, `impersonal`, or `construction_dependencies`). Stative-progressive and required-object/complement membership requires an explicit `construction_dependencies.CONSTRUCTION` fact or independent membership review; a lemma or English phrase cannot establish it. A reviewed membership decision uses unit `membership:ID:ENTRY_ID` and input hash `fingerprint({"resolutionHash":HASH,"member":MEMBER})`. A reviewed boundary uses the same binding to establish nonmembership; it cannot resolve a lexical dispute. Unknown membership always holds.

A per-entry standard review decision retains the normal lexical unit, input hash, substantive reason and evidence, and adds `sharedResolutions: {"ID":"RESOLUTION_HASH"}`. A rule approval alone supplies no entry approval. Routine DeepSeek passes for entries with original disputes or uncertain membership remain pending targeted review.

Use `--replace` to publish a changed definition. The resolution registry retains each manifest and its history; missing manifests hold readiness. Former members must remain explicit members or independently reviewed boundaries. Previous definitions remain reachable in the manifest's history; their objects and original judgments remain immutable. Changed correction or membership content requires current approvals. Entries outside the explicit membership retain unrelated approvals. When scope is uncertain, include potentially affected identities as unknown members. Missing or damaged definitions hold conservatively.
