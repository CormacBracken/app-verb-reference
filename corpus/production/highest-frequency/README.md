# Highest-frequency production work (historical)

This directory retains generation, source-evidence and accounting artifacts from
the retired highest-frequency production ticket. It is not cohort completion and
is not a lean packaging gate. The per-entry review, approval and enrichment
commands formerly documented here have been removed.

The authoritative cohort remains inventory positions 1–3431 in
`../cohorts.json`. Retained historical files include:

- `paid-usage.json` and `continuation-*`: provider usage, reservations,
  resumable state and continuation traces.
- `representative-*`, `*-decisions.json`, `*-candidate.json` and source tables:
  checkpoint state, source evidence, compact decisions and generated candidates.
- `missing-review-triage.json` and other local working files: historical triage
  and unresolved-work notes.

The per-entry review jobs, raw responses, evidence packets, escalation records,
review bindings and reservation files have been removed.

These files retain their original source identities and provenance markers.
They are history, not current approval evidence. Do not edit the unrelated
working files in this directory when rebuilding the lean corpus. Offline lean
rebuild uses:

```sh
python -m tooling.production.prepare
```

Fresh source extraction, when its pinned downloads and compiler dependencies are
available, uses `python -m tooling.production.sources` followed by
`python -m tooling.production.importer`. Neither command reopens the retired
review workflow.
