# app-verb-reference

An offline Spanish verb reference for Android. The app bundles a full-inventory lean development corpus: 7,103 of 10,291 candidates and 1,912,889 cells, including 18 preserved entries. Gloss coverage reaches 2,982 entries, while 4,125 records are source-form-only; those records use exact pinned source forms and carry source-derived short meanings where available instead of full gloss sets. The other 3,188 candidates are explicit source gaps. Bounded linguistic release checks and release acceptance remain pending. This is broad inventory coverage, not exhaustive linguistic completeness.

Run `npm ci` and `npm run check` (saved compact corpus inputs are expanded automatically, offline) for strict typechecking, module import checks and interface tests. See [app foundation and build instructions](docs/foundation.md) for module ownership, contracts, native setup and fixture limits, and [foundation evidence](docs/evidence/foundation/README.md) for verification results.

Corpus developer tooling now reproduces the pinned source inventory and prepares independent model reviews. See the [pipeline instructions](docs/corpus-pipeline.md), [corpus artifacts](corpus/README.md) and [tooling evidence](docs/evidence/corpus/README.md). A three-entry generation pilot and first-checker results are [retained here](docs/evidence/corpus/pilot-results.md); remaining checks, corrections and accepted full coverage remain pending. [The latest Umans results](docs/evidence/corpus/umans-review-results.md) record twelve completed replacement checks and the first accepted pilot entry, ser.

Completed planning and verification artifacts:

- [Specification index and implementation handoff](docs/specification.md) and [acceptance evidence checklist](docs/acceptance.md): confirmed planning handoff.
- [Domain glossary](CONTEXT.md)
- [Interaction prototype](prototypes/verb-reference.html): open directly in a browser; illustrative, unverified fixtures, not the production corpus.
- [Toolchain research](research/toolchain.md)
- [Spanish inventory research](research/spanish-inventory.md)
- [Frequency-source comparison](research/frequency-source.md)
- [CORPES inspection](research/corpes-inspection.md) and [inspection script](research/inspect_corpes.py)
- [Toolchain reproduction instructions](toolchain-smoke/README.md) and [verification results](toolchain-smoke/VERIFICATION.md), with the disposable Expo harness, locked dependencies, Maestro flows, and text evidence.
- [Subagent tool-access diagnosis](docs/diagnostics/subagent-tool-access.md)

Beads is the canonical decision tracker: run `bd show app-vs7` for the wayfinder map. [The issue export](.beads/issues.jsonl) checkpoints issues, comments, and dependencies; it is a passive snapshot, not a full Dolt database backup or the remote synchronization mechanism.

The research and toolchain artifacts were consolidated from sibling worktrees and the local `toolchain-smoke` directory on 18 November 2026. Original artifacts remain in place. Historical reports and issue comments retain their original absolute paths and observations; use the relative links above for the committed copies.

Installed tools, caches, dependencies, generated native projects/builds, screenshots, and the raw CORPES download are not included. The smoke harness is source and evidence, not a ready-installed toolchain: its `env.sh` expects tooling installed alongside it. Follow its reproduction instructions and adjust local paths when needed. To rerun the corpus inspection, supply the original TSV matching the checksum documented in the report:

```bash
python research/inspect_corpes.py /path/to/diccionario_frecuencias_corpes_alfa.tsv
```

[The completed pilot checks](docs/evidence/corpus/correction-results.md#approved-umans-checks-completed) accept ser and arrepentirse; llover remains blocked. A ten-entry expansion is prepared for cost approval.
