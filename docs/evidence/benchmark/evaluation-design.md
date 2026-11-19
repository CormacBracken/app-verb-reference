# Independent evaluation design

The evaluator is separate from the generator. Its author read the frozen sample,
requirements, primary linguistic references and the offline contract. The author
did not read generator lexical records, expander implementation, candidate
outputs or checker judgments before freezing the key. Keep
`corpus/benchmark/evaluation/` out of generation and blind checker contexts.
The lead may inspect freeze metadata, assertion counts and aggregate scoring.

The first freeze contains 100 entries and 972 assertions, including three full
279-cell form paradigms. Every sample identity has at least one selected form
assertion. This is a **partial reference key**: independent English lexical sense,
eligibility, usage-restriction and gloss-template review remains incomplete.
All 100 entries retain explicit unresolved obligations. The comparator therefore
cannot approve any entry or authorize scaling on this freeze. Infinitive identity
checks prove inventory preservation, not conjugation quality or eligibility.
Missing references are not represented as grammatical absences.

The full paradigms use separately authored endings and auxiliary rows based on
the RAE/ASALE DPD regular models. They include rare categories, both regional
profiles, compounds, complete -ra/-se alternatives and explicit absences for
inapplicable subjectless finite uses. Selected cases exercise irregular
participles, vowel changes, pronominal clitics and accent placement, and a
weather/personal-meaning distinction. English checks are semantic regex predicates
on selected meanings, not an assertion that every candidate English gloss was
independently reviewed. Regex checks are a deliberately limited automated aid;
they cannot replace independent linguistic review.

`sources.json` pins consulted primary-source URLs, edition, access date and
locally retained authored evidence notes with hashes. It does not claim an
immutable remote revision or a licensed import of RAE tables. The reference
author used facts and independently expressed judgments, imported no upstream
conjugator code/data, and obtained no redistribution grant for RAE content.
Direct shell retrieval failed because DNS/network access was unavailable; web
tool access succeeded. The notes identify that distinction. No unsupported
source was silently promoted into an adjudicated reference.

The split holds out complete lemma identities using
`sha256('eval-v1:' + entryId) mod 5 == 0`, yielding 19 heldout entries. The
known pilot examples are disclosed separately and excluded from the heldout
claim. Pattern-level generalization is not measured independently by this
lemma split: the same shared rules may occur on both sides. No key-driven tuning
of generation is permitted. A later reference adjudication must create a
versioned freeze and disclose which evaluation results predate it.

## Interface

`tooling.benchmark.compare.read_key(path)` verifies `freeze.json` against the
canonical reference hash. `score(candidates, key)` accepts an entry-ID-to-offline-
candidate mapping. Spanish cells are `candidate['detail']['cells']`; the English
pack is selected by `userLanguage == 'en'`. References select cells by `useId`.
The return object has `perEntry[entryId]` with `passed`, `failed`, `missing`,
`unresolved`, `referenceComplete`, `accepted`, `split`, `cohort`, `stratum` and
`errors`, plus summed `totals`, `keyHash` and `frozen`.

Assertions count independently from the runner's 27,900 required cells. They do
not substitute for mechanical coverage. Every attempted entry stays in the
denominator, including absent candidates and unresolved references. Errors expose
case IDs and gate names, withholding expected strings from orchestration logs.
`accepted` means the reference gate passed; the runner must additionally apply
its coverage, input review, eligibility and provenance gates. With incomplete
reference obligations it is always false, even if all curated assertions pass.

Command-line use:

```sh
python3 -m tooling.benchmark.compare --candidates PATH/entries --key corpus/benchmark/evaluation/reference-key.json --output PATH/reference-scores.json
```

Candidate filenames are the entry ID with `:` replaced by `-`, followed by
`.json`. The comparator has no generation or legacy review imports and performs
no network/model calls.

## Fault experiments

`seed_fault(candidates, name, key)` returns a deep-copied candidate mapping with
an executable isolated output mutation. The five names are
`incorrect-participle`, `missing-vos-form`, `erroneous-shared-tense-rule`,
`mistranslated-gloss` and `false-personal-use`. The shared-tense mutation affects
all selected representative entries. Seeds target the public expanded-candidate
seam, so the lead can pass each copy through the normal runner gates. They do
not themselves prove that a shared-input correction rebuilds dependencies; the
runner must separately execute that input-change/staleness experiment.

`fault_detection(candidates, key)` checks every seed against baseline targeted
assertions. A preexisting failure is marked untestable, not detected. Detection
requires all targeted previously passing cells to become comparator failures or
missing references. The report includes which gate caught the mutation.

Five evaluator tests pass, including all five seeds against an expressly
synthetic fixture, caller isolation, missing-candidate denominators and refusal
of an unfrozen key. These tests prove the comparator can detect the injected
faults; they are **not measured fault detection on real runner output** and are
not benchmark acceptance evidence. The lead runs and records the real experiment
after integration. Test fixtures are derived from the key solely to test the
comparator and are never supplied to generation.

## Work and usage accounting

This independent answer-key/delegation work belongs in one-time evaluation
cost, not recurring enrichment/checker tokens. No paid corpus calls were made.
Provider-reported token usage, cached tokens, spend and precise elapsed billing
were unavailable to this worker. `usage.json` records those values as null,
never zero. The lead must aggregate actual delegation usage when supplied by
the host, and avoid counting the same session as both implementation and
answer-key work. No maintainer adjudication or linguistic-checker approval was
fabricated. Completion of the missing independent references remains a
prerequisite to an acceptance/scale recommendation.
