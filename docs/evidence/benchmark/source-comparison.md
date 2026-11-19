# Benchmark inventory and conjugation-source comparison

The sample is frozen in `corpus/benchmark/sample.json` before source selection or tuning. `python -m tooling.benchmark.sample --verify` reproduces the selection from the pinned inventory and checks exactly 100 distinct IDs. Seed: **20261119**. Canonical sample SHA-256: `5d603da0d37189ff22592839e58ab5f21e66f7f2ec4eed9bad934d02b0278928`.

The sample also pins the canonical inventory SHA-256 as `inventory_sha256`. Its addition changes metadata only; the selected IDs and ordering remain fixed.

The frequency-ordered inventory is split at floor(N/3) and floor(2N/3). First exclude the 25 declared challenge IDs, then draw 25 entries without replacement from each third using Python `random.Random(seed).sample`, in top/middle/bottom order. Append the 25 challenges in declared order. Sampled outcomes must remain separate from challenge outcomes. The challenges include disclosed pilot examples `ser`, `arrepentirse`, `llover`, regular conjugations, suppletion, stem changes, spelling changes and irregular principal parts. CORPES identities, counts, pronominal boundaries and source line numbers are copied unchanged. No quarantine entries are introduced.

## Source assessment (19 November 2026)

No source has been selected or imported. `sources.json` records machine-readable limitations. Exact matches, ambiguous matches, regional/category coverage, alternatives and gaps are **unmeasured**, not zero. Neither a conjugator's marketing accuracy nor a prediction for a novel lemma establishes a known paradigm assignment.

| Candidate | Revision candidate | Primary evidence | Decision |
| --- | --- | --- | --- |
| verbecc | tag `v2.0.2`, reported prefix `a6d9640`; full commit unverified | [release history](https://github.com/bretttolbert/verbecc/releases), [README](https://github.com/bretttolbert/verbecc/blob/main/README.md), [license](https://github.com/bretttolbert/verbecc/blob/main/LICENSE.txt) | Promising coverage; data provenance and sample coverage unresolved. |
| mlconjug3 | `691b199c60c523edcc3f0753390f02fbd8714e0b` | [pinned Spanish XML](https://github.com/Ars-Linguistica/mlconjug3/blob/691b199c60c523edcc3f0753390f02fbd8714e0b/mlconjug3/data/conjug_manager/conjugation-es.xml), [pinned license](https://raw.githubusercontent.com/Ars-Linguistica/mlconjug3/691b199c60c523edcc3f0753390f02fbd8714e0b/LICENSE), [README](https://github.com/Ars-Linguistica/mlconjug3/blob/master/README.rst) | Candidate dictionary/predictor; sample coverage and data provenance unresolved. |

verbecc documents Spanish voseo, compound forms, alternate forms and XML template transformation for known verbs. Its repository license is LGPL v3. This is documentation evidence, not measured compliance with this app's regional profiles or 279-cell contract. Full source/data redistribution obligations need an audit of downloaded notices before any import. mlconjug3 documents Spanish and prediction for unseen verbs. Its pinned software license is MIT, copyright Ars-Linguistica 2023; covered software copies must retain the copyright and permission notice. Separate Spanish XML provenance has not been established here. Do not infer data rights solely from either software license.

The shell's upstream clone failed with `Could not resolve host: github.com`. Web access exposed project documentation and licenses, but not usable bulk XML: the pinned mlconjug3 file is too large for the displayed page; the attempted verbecc raw path was unavailable. Consequently there is no reproducible matching measurement or imported assignment. Retrying bulk acquisition and measuring exact/ambiguous matches is required before choosing an external source. Mutable README links record discovery only; they do not substitute for pinned runtime inputs.

## Compact lexical candidates

`lexicon.json` has one record per frozen ID with lemma, base lemma, pronominal flag, proposed paradigm, English lexical inflections, principal parts, overrides, senses, usage restrictions, provenance and unresolved fields. The first draft supplies 53 conservative regular paradigm candidates and 80 English inflection candidates. Unknowns are explicit `null`/`unresolved`; an unfamiliar corpus lemma is not silently normalized to a familiar one. Spelling/stem changes and suppletive verbs remain unresolved for expansion unless another bounded implementation task supplies explicit support. No candidate is independently approved.

English sets and tentative regular assignments are generated model decisions, with **no independent evidence claimed**. They require lexical and sense review. In particular `llover` retains a subjectless weather sense and unresolved personal abundance sense. The existing [llover disagreement evidence](../corpus/llover-disagreement.md) explains why neither blanket absence nor unrestricted personal rain glosses is acceptable. No absence is inferred from missing lexical data.

## Work and usage

The inventory/source worker was requested as GPT-6.1 Sol at low effort. It made no paid corpus-provider calls, imported no upstream assignments, did not inspect the hidden answer key, did not manufacture review receipts and left the pilot baseline unchanged. Agent-provider token counts and billing were not exposed by its tools; those quantities remain unavailable, not zero. Delegated implementation and candidate-writing cost belongs in the implementation/delegation bucket, separate from recurring corpus-call usage. Web/source discovery is not a linguistic approval.
