# Implementation review: app-5u1.2.2.1

Reviewed from `66aa14736612942a9423d0ebd80dd2fc7a1859cd` through implementation
commit `dfa5e82`, followed by focused verification of the corrections. Standards
and Spec were reviewed independently by fresh-context GPT-6.1 Sol agents at
medium effort. Beads supplied the ticket and parent specification; this checkout
has no `docs/agents/issue-tracker.md`.

## Standards

Two defects were found and corrected:

- Missing lexical IDs aborted a batch before per-entry handling. Invalid and
  duplicate identities now remain explicit exceptions while unrelated entries
  continue. Bundling uses the same validated lexical registry.
- A malformed lexical review invalidated every entry. Invalid decisions now
  retain scope, blocking the affected entry; shared or unidentifiable malformed
  evidence still blocks acceptance conservatively. Non-string review scopes are
  normalized to unknown scope rather than raising a type error.

Both regressions were reproduced as failing tests before correction. Focused
review verified both fixes and successful bundling with an unrelated malformed
record. No blocking standards findings remain.

One nonblocking design judgment remains: the bounded importer combines source
adaptation with tener/hacer lexical decisions. The saved compact records already
separate production expansion from source import. Broader extraction of importer
policy was not needed to complete this five-entry checkpoint.

## Spec

One defect was found and corrected: subjectless hacer glosses supplied “cold”
without delivering its construction context. They now use concise open-complement
weather glosses such as “it is … (weather)”. Spanish verb forms are unchanged.
A new independent linguistic judgment binds the corrected compact record;
previous judgments remain intact. Focused Spec review verified all 16 delivered
subjectless glosses and found no remaining defect or scope creep.

## Outcome

Standards: two defects resolved; one nonblocking design judgment. Spec: one
finding resolved. Five entries remain complete and reviewed, with all 10,286
remaining intended identities explicitly unresolved. This closes the first
checkpoint only; it does not complete the parent corpus milestone.
