# Replacement benchmark tooling

This developer-only path expands saved compact decisions, writes existing offline
entry/language-pack envelopes and scores frozen references without importing the
legacy generator, blind cell-review jobs, receipt validator or release packager.
It performs no model requests. `tooling.corpus.common` supplies serialization only.

From the app repository:

```sh
python -m tooling.benchmark.sample --verify
python -m tooling.benchmark run corpus/benchmark /tmp/benchmark-output
python -m tooling.benchmark evaluate corpus/benchmark /tmp/benchmark-output
python -m tooling.benchmark prepare-review corpus/benchmark /tmp/benchmark-review-jobs
npm run check
```

Output directories must be new, preventing leftover entry files from previous
runs. `run` accounts for exactly 100 frozen identities and 279 required uses per
entry; unresolved outputs remain visible. It withholds acceptance until
`evaluate` applies the frozen independent reference gate alongside mechanical
coverage, compact two-checker input decisions and complete usage. There is no
exception or reduced-coverage bypass. Input reviews must bind exact input hashes,
the pinned provider/model/effort, and retained job/response hashes. Nonpass
judgments remain disputes; old versions are reported as stale, not overwritten.

`review.prepare` creates ten-lexeme batches plus one shared-input batch per
checker. It sends nothing and excludes key, generator feedback and checker
verdicts. `review.ingest(job, response)` validates complete compact rows and
retains their job/response bindings. Synthetic tests use synthetic decisions;
these never enter benchmark artifacts. There is currently no replacement sender
or provider-response collector. Costed provider execution and authorization
remain prerequisites, alongside completion of linguistic inputs and references.
Do not substitute legacy cell reviews for these compact decisions.

The expander implements regular paradigms, finite/nonfinite haber compounds,
provided principal parts/overrides, alternatives, clitic placement, accents,
address profiles and explained explicit restrictions. Its output does not imply
that the 100 draft lexical records supply all these decisions. All cells trace
to lexical/shared versions and source code. Shared dependency tracking is
conservative: a shared change invalidates all affected entry-wide evidence,
even for cells whose displayed output stays the same.

Reference artifacts under `corpus/benchmark/evaluation/` are evaluator-only.
Generation and blind checker workers must not inspect them. The independent
reference freeze predates the first scoring run; its current omissions remain
explicit. Never repair generation against held-out answers or treat the synthetic
comparator fixture as generation evidence. A later adjudication needs a new
freeze version.

For measured results, limitations and remaining ticket work, see
[the benchmark report](../../docs/evidence/benchmark/results.md).
