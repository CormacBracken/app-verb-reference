# Entry meaning audit: progress for app-hcf.3

This audit is incomplete. Do not apply lexical proposals without human review, and do not close app-hcf.3 on the strength of this note.

The screened input was `corpus/lean/full.json` (SHA-256 `9a1f1c506bac9db8281ca2ed603adb4abe44b7fbe36f0b21ee474eb4ecadf855`). A preliminary screen found 2,664 entries with 2,652 distinct exact meanings matching at least one of: six or more runs of Unicode letters or digits; parentheses, square brackets or double/curly quotation marks; a colon, period, exclamation mark or question mark; or at least three semicolon-separated segments. This is a preliminary count: single straight quotation marks need distinct handling from apostrophes, and the complete screen and its coverage must be verified before closing the issue. Missing meanings were not assessed. A match does not establish an error, and the screen can miss errors.

## Candidate mechanical rule

Remove an exact, case-sensitive repeated semicolon-delimited segment after its first occurrence, retaining all other segments and their order. Match only whole segments after trimming surrounding whitespace; do not treat different spellings or partial matches as duplicates. For example, `carear`: `to bring face-to-face; to bring face-to-face; to compare, to collate; to confront (witnesses regarding contradictory testimony)` becomes `to bring face-to-face; to compare, to collate; to confront (witnesses regarding contradictory testimony)`. This addresses duplication only; the remaining flagged text still needs separate assessment. Verify each occurrence and its context before applying the rule in app-hcf.4, and do not change form data. The preliminary screen identified the following entries with repeated exact segments: perder, soliviantar, pelotear, caratular, chapar, matrimoniar, carear, desamarrar, manear, cuerpear, aspar, cunear and pelotudear. Some entries have truncated or otherwise ambiguous text, so duplicate removal alone does not resolve them.

## Remaining work

Exact repeated meanings were grouped for preliminary batching. The requested full review of remaining candidates by Luna in batches of 100 has not been completed or coverage verified. Initial batch output containing automatic truncations was rejected and must not be used. Complete grouping of mechanically recognizable repetitions, run and verify the full batch review, and produce the specified four-column human-review CSV before closing app-hcf.3. The pre-existing pilot CSV is separate and is not a complete deliverable.
