# Restricted production generation

The bounded assignment used GPT-6.1 Sol at medium effort for lexical generation.
Inputs are the exact inventory identities, 279 required uses, saved pinned
conjugate-esp 2.4.0 tables, and the source evidence in
`restricted-source-evidence.json`. Generation is distinct from independent review:
these records carry no approval and remain review-required until independently
bound decisions pass the production runner.

Reproduce the two records offline from `app/`:

```sh
python -m tooling.production.restricted
python -m tooling.production corpus/production /tmp/restricted-generation-run
```

`restricted.py` replaces only the identities for `arrepentirse` and `llover`,
preserving the five earlier lexical records and their order. It changes no shared
rules, templates, historical verdicts, review files or runtime bundle. Repeating
it produces identical compact records. `soler` is deferred: the raw source
contains conflicting defective variants, and this slice needs neither a new
absence policy nor a rushed adjudication for that optional entry.

## Arrepentirse

The source directly supplies the pronominal surfaces, including both imperfect
subjunctives, voseo, formal commands, and accented enclitic commands. The compact
expander expects bare simple forms and adds clitics. Generation strips finite
proclitics, stores `base_lemma=arrepentir`, normalizes `arrepintiéndose` to bare
`arrepintiendo`, and records bare affirmative commands. These last normalization
decisions have explicit inference provenance and require targeted independent
review against source surfaces; they are not claimed as direct bare-source
assignments. No dash or absent source field becomes a grammatical absence.

The shared constructions must reproduce `arrepiéntete`, `arrepentite`,
`arrepiéntase`, `arrepintámonos`, `arrepentíos`, `arrepiéntanse`, negative
proclisis, `arrepintiéndose`, `haberse arrepentido`, and
`habiéndose arrepentido`. Compound finite forms put the clitic before *haber*
and retain invariant `arrepentido`. The English core is *repent*; the recorded
learner sense also explains regret for one's acts and usual *de* complements.
English does not acquire an artificial reflexive pronoun.

The 16 dedicated subjectless finite uses are genuine absences for this entry,
with explanations: repenting has a grammatical subject and a matching clitic.
Omitted/generic subjects still count as subjects. Nonfinite uses remain present.

## Llover

The source has a full personal model and a defective weather model. Current DPD
usage evidence distinguishes ordinary subjectless weather from figurative
personal uses (falling or arriving abundantly) and literary transitive uses
(showering something down); first and second persons require personification or
the literary transitive sense. The saved source evidence contains the supporting
retrievals and distinguishes quantified-weather agreement from ordinary use.

The generated weather uses select third-person singular Spanish and English
*it rains / it has rained*, with both `lloviera/lloviese` and
`hubiera/hubiese llovido` retained. Personal rows use the full source morphology
and English *shower … down*, with a learner-visible figurative/literary scope on
every personal gloss. Commands are correspondingly restricted figurative or
literary uses, not ordinary commands to meteorological rain. Nonfinite glosses
explicitly state both weather and figurative/literary interpretations.

This resolves the historical categorical-impersonality disagreement by scoping
meanings and uses rather than deleting all personal forms or presenting ordinary
unrestricted personal rain. Earlier conflicting pilot/benchmark judgments are
retained unchanged. This generation note is an authored proposal, not an
independent review verdict or a maintainer exception.

## Verification at generation handoff

The production runner rendered all 279 uses for each new record with complete
English content, no mechanical errors and no unresolved lexical uses. Both new
entries were `review-required`, while the earlier five remained usable. The
runner still accounts for all 10,291 identities; seven generated entries do not
constitute full-corpus completion. Independent mechanical comparison and
linguistic review are separate work products.
