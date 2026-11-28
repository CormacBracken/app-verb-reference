# Spanish corpus: production inputs

This directory holds saved development inputs for the full-inventory lean corpus.
It is **partial development data, not a release**. Lean packaging requires no
per-entry review, approval receipt or complete-cell threshold.

The current package contains all 10,291 inventory entries and 2,442,530 included
cells: 18 preserved entries, 2,982 entries with English glosses, 4,125 exact
source-form-only records and 3,188 inferred-gap entries. It records 47,586
established absences. This is broad source-supported coverage, not exhaustive
linguistic completeness or release authorization.

## Canonical inputs

- `sources.json`, `matches.json` and `notices/` retain source identities,
  attribution, license notices, the complete ordered inventory and quarantine.
- `lexical-evidence.json` records exact dictionary sense quotations, article
  attribution and original archive/line hashes. Local Kaikki dump revisions are
  unknown; the exact compressed archive bytes are pinned instead.
- `lexicon.json`, `rules.json` and `templates.json` are the saved offline
  expansion inputs. `source-tables.json` preserves the conjugator's unmodified
  output.
- The canonical lean manifests live in `corpus/lean/`. Preserved content is
  pinned by `preserved.json`; `full.json`, `form-only.json` and `gap-forms.json`
  record the full package coverage and its inferred source-gap forms.

Entry payloads retain their internal provenance. `origin` distinguishes
`source` from `generated`, `inferred` marks inferred forms and meanings, and
`preserved` marks the pinned retained entries. Source identifiers and versions
remain alongside those markers. Keep these markers when regenerating or
packaging the corpus.

`highest-frequency/`, `evidence-store/`, `recovery-*`, `restricted-*` and
`unmatched-*` retain historical generation, source-evidence and verification
artifacts. They are not lean packaging gates. Leave unrelated active or dirty
files in those areas untouched.

## Source terms and notices

`notices/ATTRIBUTION.md`, `notices/conjugate-esp-MIT.txt`,
`notices/freedict-COPYING.txt` and `notices/freedict-tei-header.xml` carry the
required attribution and license terms. The CORPES inventory source, checksum
and Creative Commons terms are recorded in [corpus/README.md](../README.md).
Keep these notices with any distribution of the derived corpus. The Expo config
plugin in `plugins/withCorpusNotices.cjs` copies these tracked files into
`android/app/src/main/assets/notices` during Android prebuild; do not maintain
manual copies in the generated native project.

## Packaging and rebuild

From `app/`, with Python installed:

```sh
python -m tooling.production.prepare
npm run check
```

`prepare` rebuilds from the saved JSON inputs with no model service, compiler,
network or source archives. It validates the complete staged bundle, then
publishes `src/linguistic/production`. The app imports that bundle through its
existing asynchronous linguistic-data interface; runtime imports contain no
review evidence, generator or source archives.

To regenerate the lean manifests before preparation:

```sh
python -m tooling.production.lean_forms
python -c "from tooling.production.lean import build_representative_manifest; build_representative_manifest()"
python -c "from pathlib import Path; from tooling.production.lean import build_full_manifest; build_full_manifest(gap_forms_path=Path('corpus/lean/gap-forms.json'))"
python -m tooling.production.prepare
```

`lean_forms` requires the exact local Kaikki archive at
`corpus/lexicon/sources/kaikki-Spanish.jsonl.gz`, which is intentionally not
committed. `sources.json` pins its SHA-256; a different archive fails instead of
silently changing the corpus. A clean checkout without the archive stops before
overwriting `corpus/lean/form-only.json`.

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

## Retired approval workflow

The obsolete per-entry generation, independent review, exception, approval and
reviewed-release machinery has been retired. Tracked review receipts and saved
approval resolutions were removed; the lean package does not consult them.
Historical pilot, benchmark and highest-frequency artifacts may still describe
the earlier process, but they do not gate packaging and require no further
approval to build or load the lean corpus.
