# Spanish corpus: highest-frequency production checkpoint

This is **partial development data**, not a reduced-inventory release. Ticket
`app-5u1.2.2.1` delivered tener, hacer, hablar, vivir and comer.
`app-5u1.2.2.2` adds arrepentirse and llover. `app-5u1.2.2.3` adds cantar,
bailar and beber with resumable production, preserving the original CORPES
frequency order and all earlier records. `app-5u1.2.2.4` adds monitorear,
trasmitir and reubicar from explicit source-gap assignments. The highest-frequency
checkpoint adds 32 independently reviewed entries, including trabajar, salir,
llegar, pasar, decir, dar and ir. All 10,291 intended
identities remain in the progress denominator. The remaining 10,246 lack compact
lexical inputs and are explicitly unresolved; the parent corpus milestone stays open.

| Measure | Result |
| --- | ---: |
| Exact conjugator matches / source gaps | 7,073 / 3,218 |
| Morphologically complete entries | 45 |
| English-content complete entries | 45 |
| Entries with current independent compact review | 45 |
| Complete usable bundled entries | 45 |
| Required uses in these entries | 12,555 |
| Remaining unresolved inventory entries | 10,246 |

## Highest-frequency cohort

`cohorts.json` preserves all three disjoint positional memberships, including
the 3,431 highest-frequency identities in their original order. All 45 usable
entries belong to that cohort; 3,386 cohort entries remain unfinished. The ticket
remains in progress. See `highest-frequency/report.json` for separate morphology,
English, review, usability and unresolved counts by identity.

Routine generation uses pinned DeepSeek Flash 1017 at low effort. The initial
two new entries received independent Sol medium review; the maintainer then
authorized Terra low for subsequent independent review. Original disputes and
source-informed corrections remain visible with their original hashes. The
maintainer kept difficult cases pending for Sol after its account workers hit
their usage limit; saved source inputs for ser, estar, poder and haber are
preparation, not completed tables.

The four paid calls cost US$0.0225945 against this ticket's US$2 cap, with all
reservations reconciled. Account worker costs are unavailable, not zero.
`highest-frequency/paid-usage.json` retains settings, request identities, usage,
rates and reservations. See that directory's README for reproduction and the
narrowed routine-task scope. No additional paid dispatch is implicit in rebuild.

Each entry has all 279 declared uses, both regional profiles, commands,
nonfinite and compound forms, accepted alternatives and English content. Hacer
retains genuine subjectless weather uses with concise open-complement glosses
such as “it is … (weather)”. Tener's possession sense uses habitual
imperfect English instead of an unsuitable progressive. Other contextual senses
are documented in compact records. Source matches alone establish no correctness.

## Saved inputs and evidence

- `sources.json`, `matches.json` and `notices/` retain content identities,
  attribution, license notices, the complete ordered inventory and quarantine.
- `lexical-evidence.json` records exact dictionary sense quotations, article
  attribution and original archive/line hashes. Local Kaikki dump revisions are
  unknown; the exact compressed archive bytes are pinned instead.
- `lexicon.json`, `rules.json` and `templates.json` are the saved offline expansion
  inputs. `source-tables.json` preserves the conjugator's unmodified output.
- `review-evidence/` contains actual independent GPT-6.1 Sol medium-effort account
  subagent judgments bound to exact input hashes. The initial negative nosotros
  command-gloss dispute is preserved. Separate correction judgments approve
  changed lexical inputs and the scoped template contract. The runner enforces
  mandatory hortative overrides rather than relying on a review claim alone.
- `mechanical-verification.json` records a separate mechanical snapshot and 600
  exact compound-form comparisons. Its fingerprints intentionally retain the
  pre-correction snapshot. Current complete coverage/review status is in
  `output/report.json`; mechanical coverage is not linguistic certification.
- `generation-notes.md` documents generation separately from independent review.
  The fresh final reviewer did not receive generator reasoning or other verdicts.

This production path implements the parent's revised compact-decision policy.
It does not reuse, relabel or change historical pilot approvals, benchmark
results, or the benchmark's pinned two-provider checker identities. Saved-input
rebuilding performs no model calls or separately billed API work. Fresh
highest-frequency generation has the costs recorded above. Host token/cost measurements for
account subagents are unavailable and are not reported as zero.

## Rebuild and inspect

From `app/`, with Python installed:

```sh
python -m tooling.production corpus/production /tmp/verb-rebuild --bundle /tmp/verb-bundle
npm run check
```

Before retiring review receipts or preparing a full lean package, run
`python -m tooling.production.preservation`. It compares every passed saved
state and entry payload with the full lean manifest and checks every preserved
pin against the full manifest, without re-expanding candidates or reopening
review evidence. Exit 0 requires `--expected-approved-states` to name a trusted,
complete expected approved-state identity set and requires every pin to have a
matching passed saved state and saved entry. The historical approved-state set
has not yet been established, so the default run is incomplete and exits
nonzero. On 26 November 2026 the saved output had 947 observed passed states
with matching entry and full-manifest hashes, but three preserved entries
(`es:entry-05916`, `es:entry-07800`, `es:entry-09391`) lack a saved state and
entry. The audit therefore does not establish full preservation and must not be
treated as authorization to retire review receipts.

Rebuilding requires only saved JSON and local tooling, with no model service,
compiler, network or source archives. The runner saves each attempted entry's
candidate and explicit state before advancing, and accounts for every remaining
inventory entry in its full report. It isolates malformed local lexical inputs and lexical review failures, retaining unrelated usable entries. Invalid identities remain in an explicit exception list.
Shared or lexical input changes invalidate dependent reviews. Bundling rechecks
current input/review bindings and mechanical completeness before writing files.
The runner atomically publishes each candidate and its hash-bound state, flushing
files and directories before advancing. Resume validates saved hashes and all
required uses, reuses current candidates, rebuilds corrupt or affected entries,
and always reevaluates current review evidence. Candidate bytes and modification
times stay unchanged when reused. Operational timestamps do not define content
identity. Changed lexical inputs affect that entry; changed shared inputs affect
their dependents. Historical judgments remain visible as stale evidence.

Local reads and writes have at most three attempts per boundary. Exhausted
entry failures remain visible as `technical-error` with the exact entry and path;
unrelated entries continue. Malformed records and reviews are isolated to their
identifiable scope, while unidentifiable review failures cannot approve any
entry. Linguistic disputes receive no agreement-seeking retry. This saved-input
path has no remote response transport or paid provider calls. A failure to write
the final report remains a run failure; already committed entry states survive.

To regenerate ignored app artifacts after an approved linguistic correction:

```sh
npm run prepare:corpus
```

The app imports this generated bundle through its existing async linguistic-data
interface. Catalogue order comes from the full inventory, not lexical input
order. Runtime imports contain no reviews, generator, validation or source
archives. Existing foundation fixtures remain solely test inputs.

Source import, when the pinned development downloads and installed conjugator
build dependencies are available, is separately reproducible:

```sh
python -m tooling.production.sources
python -m tooling.production.importer
```

The source adapter compiles upstream TypeScript in a temporary directory and
saves outputs before expansion. The original archives are development inputs;
the 98 MB Kaikki archive is not needed for offline rebuild or bundled lookup.
The pinned upstream source files are retained with their MIT notice.

Validation exercises the production runner and actual bundled lookup. It covers
all 279 uses and English records for each bundled entry, pronominal clitics and stress, restricted weather and
figurative senses, grouped alternatives with retained subject meanings, representative irregular
forms, voseo, rare categories, alternatives, hortatives, possession aspect,
weather usage, malformed input isolation and stale-review rejection. An offline
Android Metro export establishes packaging, not installed-device or release
certification. The broader corpus and release milestones remain separate.

## Continued production and recovery

`recovery-source-tables.json` retains the unmodified source results for cantar,
bailar and beber; `recovery-source-evidence.json` retains their exact dictionary
records, selected learner senses and archive/line hashes. Attribution and license
notices remain in `notices/`. `recovery-generation.py` reproduces this bounded
source import without replacing earlier records. The saved lexical inputs alone
suffice for ordinary offline rebuilding; source archives and compilers are only
needed to repeat extraction.

`review-evidence/recovery-linguistic-review.json` records fresh independent
decision-level judgments for the three entries and llover's scoped expansion
binding. Its earlier judgments remain intact. Recovery/reporting changes now
leave the unchanged linguistic expansion binding alone; only the production
expansion function source is bound, rather than the whole runner file.
`recovery-mechanical-verification.json`, `recovery-offline-verification.json`
and `recovery-code-review.md` record separate mechanical, rebuild/packaging and
code/spec checks. Account subagent token and cost measurements are unavailable.

## Pronominal and restricted entries

`restricted-source-tables.json` retains unfiltered conjugator results, including
both personal and defective llover paradigms. `restricted-source-evidence.json`
adds exact dictionary evidence and primary-source usage references. Soler evidence
is retained for future production; this checkpoint does not deliver its table.
`python -m tooling.production.restricted` reproduces the two new compact records
without replacing the earlier five. Normalization of source enclitic surfaces to
bare expansion inputs is explicitly recorded as inference and receives targeted
independent review.

Arrepentirse supplies subject-agreeing clitics, stressed enclitic commands,
compound forms and both imperfect-subjunctive alternatives. Its dedicated
subjectless cells explain genuine absence; omitted subjects remain personal.
Llover distinguishes ordinary subjectless weather rain from figurative or literary
personal uses. Personal glosses use “shower … down” and carry their usage scope;
first/second persons require personification or literary transitive usage.
Nonfinite glosses identify both senses. No source dash becomes grammatical
absence. The historical categorical-personal-absence dispute is resolved for
these new compact inputs by source-informed adjudication and independent review;
the original candidates and verdicts remain unchanged.

New review evidence is saved separately in `review-evidence/`. The production
scope construction has its own hash-bound review unit for llover; prior lexical
and shared-construction approvals remain bound to their original inputs.
`restricted-mechanical-verification.json` records source comparisons separately
from linguistic review. See `restricted-generation.md` for generation provenance
and `restricted-adjudication.json` for the final source-informed disposition.
`restricted-code-review.md` records the independent two-axis code review and
final checks; `restricted-offline-verification.json` pins this checkpoint’s
rebuild and offline Android packaging evidence.


## Explicit source-gap assignments

The unmatched checkpoint covers three original gaps without changing the pinned
7,073 exact matches / 3,218 initial gaps. Monitorear is a regular -ear omission;
trasmitir preserves the recorded spelling variant; reubicar needs c/qu spelling
alternation. Saved source evidence, compact assignments and independent lexical
judgments distinguish attestation from inferred profile or paradigm decisions.
The earlier frequency identities and all historical judgments remain intact.

`unmatched-assignments.json` records the selected measured identities, diagnostic
forms and complete compact records. `unmatched-source-evidence.json` retains the
local dictionary extracts and additional lexical references. Source attribution
and applicable notices remain in `notices/`. See `unmatched-generation.md` for
extraction provenance, separately from `review-evidence/unmatched-linguistic-review.json`.

Reproduce only these explicit assignments offline, preserving unrelated records:

```sh
python -m tooling.production.unmatched --destination /tmp/unmatched-lexicon.json
```

Omit `--destination` to update the production lexicon. The importer never assigns
an arbitrary unmatched lemma to a regular paradigm. At the runner boundary, a
source-gap record without an explicit assignment and evidence remains
`source-assignment-missing`, independently of English content and review.
Current assignment totals are separate from usable-table totals; a source
assignment alone does not establish a complete or reviewed entry. Missing lexical
inputs, morphology, English content and independent review remain visible per
identity. Unrelated entries continue through the existing resumable runner.

`unmatched-mechanical-verification.json` and `unmatched-offline-verification.json`
record mechanical coverage and deterministic rebuild/packaging separately from
linguistic approval. `unmatched-code-review.md` records the two-axis code review.
No new external API spending is required; account worker token/cost measurements
are unavailable, rather than reported as zero.

Compact lexical records, rules, templates, inventory, source assignments and review
evidence are canonical. Expanded app JSON, JavaScript bundler adapters, declarations,
metadata and resumable runner output are disposable. Development, tests and Metro
prepare these offline; see [the artifact workflow](../../docs/foundation.md#offline-production-assets).
Historical batch candidates, original responses and review bindings remain audit
evidence and must not be deleted as generated build output.
