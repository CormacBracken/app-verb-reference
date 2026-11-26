# Lean release retry: pivotar (`es:entry-07371`)

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Scope: retry of **pivotar only**; no other verbs were inspected
- Release status for this verb: **reviewed; all 16 absence cells assessed**
- Result: **No wrong or unsupported displayed form, gloss, or absence claim
  found; pivotar is reviewed**

## Identity and sample membership

The packaged entry is `es:entry-07371` with infinitive `pivotar` and displayed
short meaning `to pivot` in `src/linguistic/production/catalogue.json`. The
frozen sample reports it as `rank: 3278`, `count: 94`, cohort `sampled`, stratum
`top`. The frozen sample still verifies:

```text
$ python3 -m tooling.benchmark.sample --verify
{"entries": 100, "sample_sha256": "5d603da0d37189ff22592839e58ab5f21e66f7f2ec4eed9bad934d02b0278928"}
```

The packaged record is structurally complete: 279 detail cells, 279 matching
content entries, 263 `forms` cells and 16 `absence` cells. No packaged form cell
is empty, and every cell has either glosses or an absence explanation. Provenance
is `source` / `conjugate-esp` 2.4.0 with `inferred: false`; that describes origin,
not independent correctness.

## References used

The supplied files were `/tmp/verb-pivotar-reference.txt` and the follow-up
`/tmp/pivotar-voseo-reference.txt`, both 2026-11-26 browser search retrievals.
These are search extracts, not direct source access. No live network fetch was
used. The originally usable extracts were:

| Reference | What it supplied |
| --- | --- |
| [SpanishDictionary.com conjugation extract](https://www.spanishdict.com/conjugate/pivotado) | Full standard conjugation table used below: present through future-perfect, the subjunctive tenses, affirmative/negative commands, participles, and `to pivot` |
| [Cambridge Spanish-English extract](https://dictionary.cambridge.org/dictionary/spanish-english/pivotar) | `pivotar` as `verb [intransitive]`; `dar vueltas sobre un eje` = `to pivot, to swivel`; sports sense `to pivot`; subject-bearing examples `Mi silla de escritorio pivota` and `El jugador pivotó...` |
| [Collins Spanish-English extract](https://www.collinsdictionary.com/es/diccionario/espanol-ingles/pivotar) | `verbo intransitivo`; sports `to pivot`; `pivotar alrededor de` = `to revolve around`; `pivotar en política` = `to switch allegiances in politics`; present, future, preterite and imperfect forms |
| [SpanishDictionary.com translation extract](https://www.spanishdict.com/translate/pivotar) | `intransitive verb`; rotation and sports senses `to pivot`; examples with a grammatical subject |

The follow-up file supplied these additional extracts:

| Reference | What it supplied |
| --- | --- |
| [WordReference conjugation extract](https://www.wordreference.com/conj/esverbs.aspx?v=pivotar) | An explicit `vos` column across all 16 finite categories and both commands, including `pivotás`, `pivotá`, and `has pivotado`; it also lists `pivotés` as an alternative in the present subjunctive and negative command |
| [Wordkers Conjugador extract](https://conjugar.wordkers.com/pivotar) | Explicit `vos pivotás` and `vos pivotá`; `infinitivo compuesto: haber pivotado`; `gerundio compuesto: habiendo pivotado`; also the present-perfect variant `vos habés pivotado` |
| [Berges Institute extract](https://www.bergesinstitutespanish.com/spanish-verb-conjugations/pivotar) | Explicit `pivotás (vos)` and `pivotá (vos)`; the present-subjunctive variant `pivotés (vos)` |
| [Infopédia Spanish verb extract](https://www.infopedia.pt/dicionarios/verbos-espanhois/pivotar) | Explicit `tú / vos` rows through the tense tables, including `pivotas / pivotás` |
| [Esfacil conjugation extract](https://www.esfacil.eu/es/verbos/conjugacion/2718-pivotar.html) | A dedicated **Voseo** section with present `pivotás` and affirmative imperative `pivotá` |

The SpanishDictionary.com and inglés.com follow-up pages repeated the statement
that Argentine `vos` conjugations are displayed, but the extracts still omitted
the `vos` rows themselves; they were not counted as direct form evidence. The
EGU hit was Galician, not Spanish, and was excluded.

The following original extracts were present but did **not** provide usable
evidence:

- [RAE DLE `pivotar`](https://dle.rae.es/pivotar): the extract stops at the page
  navigation (`L0`-`L42`), before any definition.
- [Wiktionary `pivotar`](https://en.wiktionary.org/wiki/pivotar): the extract
  stops in the navigation sidebar (`L0`-`L34`), before the Spanish entry.
- [RAE grammar index](https://www.rae.es/sites/default/files/indice_de_contenidos_manual_nueva_gramatica_de_la_lengua_espanola.pdf)
  lists a section on impersonal constructions, and the
  [BRAE article](https://revistas.rae.es/brae/article/view/696/1171) says
  impersonality is constructional rather than a property of verbs. Neither makes
  a statement about `pivotar`.

Irrelevant search hits for `puntar`, `podar`, `puntear`, `poner` and `sujetar`
were excluded and were not treated as verb inspections.

## Form checks

The entry is a regular `-ar` verb with no stem change or spelling change in the
standard paradigm. Its only non-shared regional forms are voseo forms. I compared
all 263 form cells category by category against both extract files. A
string-presence check across the extracts returned:

```text
{"form_cells": 263, "string_present": 263, "mismatches": []}
```

That covers 240 non-`vos` finite/command cells, 18 explicit `vos` cells, and five
nonfinite cells. Each string match was then checked for the same category,
person/tense, and profile. No form-evidence gap remains for this entry.

### One person per displayed tense

All 16 finite categories were present. Representative packaged cells, each with
the matching reference form:

| Category | Packaged cell | Form | Reference match |
| --- | --- | --- | --- |
| present | `cell-001` (yo) | `pivoto` | SpanishDictionary present `yo pivoto` |
| preterite | `cell-016` (yo) | `pivoté` | SpanishDictionary preterite `yo pivoté` |
| imperfect | `cell-031` (yo) | `pivotaba` | SpanishDictionary imperfect `yo pivotaba` |
| future | `cell-046` (yo) | `pivotaré` | SpanishDictionary future `yo pivotaré` |
| conditional | `cell-061` (yo) | `pivotaría` | SpanishDictionary conditional `yo pivotaría` |
| present-perfect | `cell-076` (yo) | `he pivotado` | SpanishDictionary perfect present |
| pluperfect | `cell-091` (yo) | `había pivotado` | SpanishDictionary perfect past |
| future-perfect | `cell-106` (yo) | `habré pivotado` | SpanishDictionary perfect future |
| conditional-perfect | `cell-121` (yo) | `habría pivotado` | SpanishDictionary perfect conditional |
| preterite-anterior | `cell-136` (yo) | `hube pivotado` | SpanishDictionary perfect preterite |
| present-subjunctive | `cell-151` (yo) | `pivote` | SpanishDictionary present subjunctive |
| imperfect-subjunctive | `cell-166` (yo) | `pivotara` / `pivotase` | SpanishDictionary both imperfect-subjunctive alternatives |
| present-perfect-subjunctive | `cell-181` (yo) | `haya pivotado` | SpanishDictionary perfect-subjunctive present |
| pluperfect-subjunctive | `cell-196` (yo) | `hubiera pivotado` / `hubiese pivotado` | SpanishDictionary perfect-subjunctive past |
| future-subjunctive | `cell-211` (yo) | `pivotare` | SpanishDictionary future subjunctive |
| future-perfect-subjunctive | `cell-226` (yo) | `hubiere pivotado` | SpanishDictionary perfect-subjunctive future |

All other persons in each category were also read. Examples of the less obvious
columns include `cell-020` preterite nosotros `pivotamos`, `cell-035` imperfect
nosotros `pivotábamos`, `cell-066` conditional vosotros `pivotaríais`, and
`cell-111` future-perfect vosotros `habréis pivotado`.

### Nonfinite forms

| Cell | Packaged form | Result |
| --- | --- | --- |
| `cell-259` | `pivotar` | Directly matches the infinitive `pivotar` |
| `cell-260` | `pivotando` | Directly matches the participle/gerund extract `pivotando` |
| `cell-261` | `pivotado` | Directly matches the participle extract `pivotado` |
| `cell-262` | `haber pivotado` | Directly matches Wordkers `infinitivo compuesto: haber pivotado`; gloss `to have pivoted` |
| `cell-263` | `habiendo pivotado` | Directly matches Wordkers `gerundio compuesto: habiendo pivotado`; gloss `having pivoted` |

### European and Latin American profiles

The European profile uses `tú` and `vosotros`; the Latin American profile uses
`vos`. The non-`vos` Latin American cells are the same as their European
counterparts and match the extract:

- European: `cell-002` present `tú pivotas`; `cell-006` present
  `vosotros pivotáis`; `cell-244` affirmative command `vosotros pivotad`;
  `cell-253` negative command `vosotros no pivotéis`.
- Latin American: `cell-010` present `vos pivotás`; `cell-246` affirmative
  command `vos pivotá`; `cell-255` negative command `vos no pivotes`.
- Shared Latin American examples: `cell-011` `él/ella/usted pivota`; `cell-013`
  `nosotros pivotamos`; `cell-014` `ellos/ellas/ustedes pivotan`.

All 18 `vos` cells are now directly checked. WordReference's explicit `vos` rows
match every packaged form: present `pivotás`; preterite `pivotaste`; imperfect
`pivotabas`; future `pivotarás`; conditional `pivotarías`; the five compounds,
including `has pivotado` and preterite anterior `hubiste pivotado`; present
subjunctive `pivotes`; imperfect subjunctive `pivotaras` / `pivotases`; the
three perfect subjunctives; future subjunctive `pivotares`; affirmative command
`pivotá`; and negative command `no pivotes`. `pivotás` is additionally displayed
by Wordkers, Berges, Infopédia, and Esfacil; `pivotá` is additionally displayed
by Wordkers, Berges, and Esfacil.

The references expose optional voseo variants not selected by the packaged
single-column `latin-american` profile, whose `vos` glosses are labeled
Rioplatense: Wordkers has present perfect `vos habés pivotado`, while
WordReference and the package have `vos has pivotado`; Berges and WordReference
also list `pivotés` beside `pivotes`. These are not mismatches in the displayed
forms, but they show that the profile does not represent all voseo variants.

## Gloss checks

All 263 form cells have non-empty English glosses. The displayed short meaning is
`to pivot`, supported by Cambridge, Collins and SpanishDictionary.com. Per-cell
glosses are consistent with the tense, person and regional label. Examples:

- `cell-031`: `I was pivoting | I used to pivot`
- `cell-136`: `I had pivoted (immediately before another past event)`
- `cell-166`: `that I pivoted | if I pivoted`
- `cell-211`: `if/when I should pivot (rare)`
- `cell-241`: `pivot! (you (informal singular))`
- `cell-263`: `having pivoted`

The reference also attests senses not displayed by the lean entry: `to swivel`,
`to revolve around`, `to switch allegiances in politics`, and figurative
`to depend on`. The displayed `to pivot` is correct, but it is not an exhaustive
lexical account. The frozen
`corpus/benchmark/evaluation/reference-key.json` still records full independent
lexical-sense review as unresolved and says no independently verified English
gloss reference existed in that freeze; the supplied Cambridge/Collins extracts
now support the displayed gloss, but the frozen key itself was not edited.

## Absence checks

Cells `cell-264` through `cell-279` are the 16 no-profile, subjectless slots in
the 16 finite categories. Every one has the same explanation:

> In this lexical use the verb has a grammatical subject; no dedicated
> subjectless impersonal form applies. An omitted or generic subject is still a
> subject.

Assessment under the ticket's sense-specific standard:

- The reference definitions consistently present the displayed sense as an
  intransitive, subject-bearing rotation/sports sense. Cambridge explicitly
  labels it `verb [intransitive]` and gives `Mi silla de escritorio pivota`;
  SpanishDictionary.com gives `La computadora pivota...` and
  `El jugador pivotó...`; Collins also classifies it as `verbo intransitivo`.
  This is authoritative grammatical evidence for the displayed construction:
  the lexical use is subject-bearing, so no separate subjectless lexical form is
  part of this entry.
- The claim is **accepted in the narrow structural sense stated in the packaged
  explanation**. It does not assert that an impersonal construction such as
  `se pivota` is impossible, and the ticket does not require that broader proof.
  The explanation is accurate for the displayed sense and the 16 absence slots
  without being a universal nonexistence claim.
- All 16 cells (`cell-264` through `cell-279`) are therefore **assessed and
  accepted**. Neither a pivotar-specific statement about impersonality nor the
  generic RAE/BRAE material is required to establish the narrowly worded claim;
  the dictionary classification and subject-bearing examples are sufficient
  evidence for it.

The follow-up voseo extracts are form evidence and do not bear on the absence
claim. That does not leave a gap in this assessment under the ticket's
sense-specific standard.

No supplied reference addresses impersonality regionally for `pivotar`, so the
single no-profile set applying to both profiles remains consistent with the
displayed evidence.

## Findings

- No serious form, accent, person, tense, profile or gloss error was found in
  the 263 directly checked form cells; all 263 form cells have non-empty,
  tense/person-appropriate glosses.
- The regular paradigm is internally consistent: no stem change, no irregular
  preterite or future stem, and the stressed forms match the extract
  (`pivoté`, `pivotó`, `pivotáis`, `pivotábamos`, `pivotáramos`).
- The direct-voseo gap is resolved: `pivotás`, `pivotá`, and all 16 shared `vos`
  forms match explicit `vos` rows. Optional `habés` and `pivotés` variants are
  outside the packaged profile, not evidence against its selected forms.
- The two compound nonfinites are explicitly attested, not merely inferred:
  `haber pivotado` and `habiendo pivotado` match Wordkers' compound nonfinite
  rows.
- The displayed short meaning is supported. The lean entry is less exhaustive
  than the reference sense range; that is a lexical-scope limitation, not a wrong
  displayed meaning.
- The identical absence explanation is generated by the importer default for
  subject-bearing lexical uses. Its generic origin is not a defect for pivotar:
  the recorded dictionary evidence supports applying that narrow explanation to
  this displayed sense. This report makes no code fix.

## Review status and remaining work

Pivotar is **reviewed**: all 263 form cells were assessed against the conjugation
extracts, and all 16 absence cells were assessed against the recorded dictionary
classification and subject-bearing examples. No displayed claim requires a
qualification or suppression.

The bounded-release task still has an open **99-verb inspection**: this retry
covers one of the frozen sample's 100 verbs, so the other 99 remain outside this
note and the ticket stays open for them. This report does not convert the
single-verb result into a corpus-wide release.

Systemic issues requiring fresh checks outside this single-verb retry:

- `tooling/production/importer.py` uses the same generic subjectless-absence
  default for its bounded regular-verb imports. Pivotar's application is
  supported by its evidence, but whether other production records received
  adequate per-sense absence evidence needs fresh checks, especially verbs with
  impersonal, weather, or defective uses.
- The single `latin-american` profile uses `vos` as its informal singular. The
  reference describes voseo as used in Argentina and parts of Latin America, not
  uniformly across all of Latin America. This is a profile-design limitation
  that should be checked for other entries, not a pivotar form error. The
  `habés`/`pivotés` variants show that one `vos` column cannot represent every
  voseo variety.
- The original SpanishDictionary.com extracts omitted a visible `vos` row even
  while saying Argentine voseo was displayed. This retry closed pivotar's gap
  with sources that include actual `vos` tables; other entries still need a
  source with explicit `vos` rows, not merely a statement that such forms exist.

## Limitations

This is a bounded single-verb check using offline search extracts. It supports a
reviewed status for pivotar, not a corpus-wide accuracy claim, and it does not
override the frozen reference-key's unresolved lexical-sense status or inspect
any other verb. No file other than this evidence note was modified by this
retry; pre-existing unrelated worktree changes were left untouched, and no
commit was made. The two compound nonfinites currently have one explicit extract
(Wordkers); this is direct evidence, but not multi-source confirmation.
