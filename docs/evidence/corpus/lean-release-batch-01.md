# Lean release batch 01: pivotar, estigmatizar, atrofiar, desanimar, ayunar

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Batch: first five frozen sampled verbs
- Release status: **blocked for this batch**
- Verbs reviewed: **none**

## Sample identity

All five entries belong to the frozen `sampled` cohort, not the `challenge`
cohort. Each is in the `top` stratum.

The sample selection was verified without rewriting it:

```text
$ python3 -m tooling.benchmark.sample --verify
{"entries": 100, "sample_sha256": "5d603da0d37189ff22592839e58ab5f21e66f7f2ec4eed9bad934d02b0278928"}
```

| Lemma | Entry ID | Rank | Corpus count | Short meaning |
| --- | --- | ---: | ---: | --- |
| pivotar | `es:entry-07371` | 3278 | 94 | to pivot |
| estigmatizar | `es:entry-05160` | 1996 | 459 | to stigmatize someone |
| atrofiar | `es:entry-01035` | 2914 | 150 | to cause atrophy in something (such as tissue or a body part) |
| desanimar | `es:entry-03030` | 2141 | 387 | to discourage someone |
| ayunar | `es:entry-01501` | 2952 | 143 | to fast (abstain from food) |

## Packaged cells inspected

The actual packaged records were read from:

- `src/linguistic/production/es-entry-07371.json`
- `src/linguistic/production/es-entry-05160.json`
- `src/linguistic/production/es-entry-01035.json`
- `src/linguistic/production/es-entry-03030.json`
- `src/linguistic/production/es-entry-01501.json`
- `src/linguistic/production/catalogue.json`
- `src/linguistic/production/build.json`

Each entry has 279 detail cells and 279 matching content entries: 240 finite
form cells, 18 command cells, five nonfinite cells, and 16 subjectless
impersonal absence cells. No packaged form cell is empty, no content entry is
missing, and every absence has an English explanation. All five have
`source` provenance from `conjugate-esp` 2.4.0 with `inferred: false`; this
describes origin, not independent correctness.

The 16 absences in each entry are the subjectless slot in each of the 16 finite
tense categories. They carry the same explanation: the selected lexical use has
a grammatical subject, so a dedicated subjectless impersonal form does not
apply. These absences were **read but not linguistically assessed**.

Structural inspection counts:

| Lemma | Cells read | Form cells | Absence cells | Independent reference checks |
| --- | ---: | ---: | ---: | ---: |
| pivotar | 279/279 | 263 | 16 | 0/279 |
| estigmatizar | 279/279 | 263 | 16 | 0/279 |
| atrofiar | 279/279 | 263 | 16 | 0/279 |
| desanimar | 279/279 | 263 | 16 | 0/279 |
| ayunar | 279/279 | 263 | 16 | 0/279 |

Reading the packaged data is not a pass. No infinitive, nonfinite form, finite
person, regional profile, irregular spelling, short meaning, or absence claim
was compared with an independently accessible authoritative reference.

## Reference access

The following external references were attempted with
`curl -I -L --connect-timeout 3 --max-time 5`. Every request failed before a
response because DNS was unavailable.

| Reference | Result |
| --- | --- |
| `https://dle.rae.es/pivotar` | `curl: (6) Could not resolve host: dle.rae.es` |
| `https://www.rae.es/dpd/pivotar` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://en.wiktionary.org/wiki/pivotar#Spanish` | `curl: (6) Could not resolve host: en.wiktionary.org` |
| `https://dle.rae.es/estigmatizar` | `curl: (6) Could not resolve host: dle.rae.es` |
| `https://www.rae.es/dpd/estigmatizar` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://en.wiktionary.org/wiki/estigmatizar#Spanish` | `curl: (6) Could not resolve host: en.wiktionary.org` |
| `https://dle.rae.es/atrofiar` | `curl: (6) Could not resolve host: dle.rae.es` |
| `https://www.rae.es/dpd/atrofiar` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://en.wiktionary.org/wiki/atrofiar#Spanish` | `curl: (6) Could not resolve host: en.wiktionary.org` |
| `https://dle.rae.es/desanimar` | `curl: (6) Could not resolve host: dle.rae.es` |
| `https://www.rae.es/dpd/desanimar` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://en.wiktionary.org/wiki/desanimar#Spanish` | `curl: (6) Could not resolve host: en.wiktionary.org` |
| `https://dle.rae.es/ayunar` | `curl: (6) Could not resolve host: dle.rae.es` |
| `https://www.rae.es/dpd/ayunar` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://en.wiktionary.org/wiki/ayunar#Spanish` | `curl: (6) Could not resolve host: en.wiktionary.org` |
| `https://www.rae.es/diccionario-estudiante/docs/conjugaciones-verbales.pdf` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://www.rae.es/dpd/ayuda/modelos-de-conjugacion-verbal` | `curl: (6) Could not resolve host: www.rae.es` |
| `https://kaikki.org/dictionary/Spanish/` | `curl: (6) Could not resolve host: kaikki.org` |

The repository's local reference state does not fill this gap:

- `corpus/benchmark/evaluation/reference-key.json` lists all five as
  unresolved. Their only case source is `corpes-identity`, which establishes
  identity, not forms or meanings. The key explicitly states that full
  independent lexical-sense, eligibility, alternative and restriction review is
  incomplete and that no independently verified English gloss reference exists
  for these entries in that freeze.
- `corpus/production/rules.json` cites the RAE student conjugation PDF and the
  ASALE/DPD conjugation-model page, but neither source snapshot is retained
  locally, and both hosts were unreachable.
- `corpus/lexicon/sources/kaikki-Spanish.jsonl.gz` is present and hash-pinned,
  but it is a Wiktionary-derived development input with unknown dump/extractor
  revision. Its own notice says source presence is not independent linguistic
  approval.
- `corpus/production/lexical-evidence.json` retains exact lexical quotations for
  only five pilot entries; none of the five lemmas in this batch is present.

## Per-verb status and incomplete checks

| Lemma | Forms and nonfinite | One person per displayed tense | European and Latin American profiles | Irregular/absence cells | Short meaning and absence claims | Status |
| --- | --- | --- | --- | --- | --- | --- |
| pivotar | Not independently checked | Not independently checked | Not independently checked | Not independently checked | Not independently checked | **Not reviewed** |
| estigmatizar | Not independently checked | Not independently checked | Not independently checked | Not independently checked | Not independently checked | **Not reviewed** |
| atrofiar | Not independently checked | Not independently checked | Not independently checked | Not independently checked | Not independently checked | **Not reviewed** |
| desanimar | Not independently checked | Not independently checked | Not independently checked | Not independently checked | Not independently checked | **Not reviewed** |
| ayunar | Not independently checked | Not independently checked | Not independently checked | Not independently checked | Not independently checked | **Not reviewed** |

## Findings and limitations

- The frozen sample verifies and the packaged records are structurally
  complete, but no linguistic correctness finding can be made without
  trustworthy reference access.
- No serious or minor linguistic error is reported for this batch, and no verb
  is claimed clean. The absence of a recorded error reflects an incomplete
  check, not a pass.
- Release remains blocked for all five verbs. A later attempt must retry
  authoritative references and complete every per-verb check before any status
  other than **Not reviewed** is recorded.
