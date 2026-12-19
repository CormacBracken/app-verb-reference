# app-verb-reference

An offline Spanish verb reference for Android. The current bundle includes 10,278 of the 10,291 inventory entries; 13 are omitted under the recorded reviewed-exclusion or unavailable-form rules. It includes English glosses for 5,949 entries and retains source-versus-generated markers. The bounded linguistic inspection is complete and the maintainer has accepted the corpus; API 30 packaged-app acceptance is documented in [the emulator evidence](docs/evidence/acceptance-api30/README.md). This is broad inventory coverage, not exhaustive linguistic completeness.

Run `npm ci` and `npm run check` (saved compact corpus inputs are expanded automatically, offline) for strict typechecking, module import checks and interface tests. See [app foundation and build instructions](docs/foundation.md) for module ownership, contracts, native setup and fixture limits, and [foundation evidence](docs/evidence/foundation/README.md) for verification results.

Corpus developer tooling reproduces the pinned source inventory and prepares the offline lean corpus from saved local inputs. See the [pipeline instructions](docs/corpus-pipeline.md), [corpus artifacts](corpus/README.md) and [historical tooling evidence](docs/evidence/corpus/README.md). The earlier per-entry review and approval workflow is retired; its remaining pilot artifacts are retained as history, not as packaging gates.

Completed planning and verification artifacts:

- [Specification index and implementation handoff](docs/specification.md) and [acceptance evidence checklist](docs/acceptance.md): confirmed planning handoff.
- [Physical Pixel 2 evidence](docs/evidence/physical-pixel2/README.md): connected-device checks, user-reported offline and reboot results, and bounded performance observations accepted by the maintainer; the maintainer accepted an explicit exception for direct offline default-network confirmation.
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

The lean corpus packages and loads without any historical review receipt. Source terms, required notices and the internal source-versus-generated markers remain in the corpus.
