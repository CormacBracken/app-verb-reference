# Reference coverage of lean corpus gaps

The 3,188 omitted entries in `corpus/lean/full.json` were compared with the
locally pinned Kaikki Spanish archive referenced by
`corpus/production/sources.json`. A single pass matched the inventory lemma
exactly against records whose `pos` is `verb` and whose `forms` array is
nonempty. This finds **670 of 3,188** omitted lemmas with some form data.

This is a raw availability count, not a count of complete or importable
paradigms. Records can contain combined object forms, alternative spellings,
and forms with tags that need interpretation; multiple lexical entries may
share a lemma. Mapping and validation must exclude unsupported forms and
preserve regional distinctions. The archive does not cover all gaps, so
pattern-based generation remains necessary.

Examples with form arrays include `reinventar`, `ponchar`, `desplomar`,
`reprogramar`, and `tuitear`. The archive's declared distribution terms and
the existing source notices must be assessed for the intended distribution.
