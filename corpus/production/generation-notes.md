# Initial five-entry compact import

This is historical generation evidence; the per-entry review workflow is retired. The saved compact decisions, source tables and lexical evidence remain as source and provenance records.

The importer selects the exact measured inventory identities tener (es:entry-09734), hacer (es:entry-05700), hablar (es:entry-05698), vivir (es:entry-10225), comer (es:entry-02253), retaining source frequency order and nonpronominal identity. Native counts remain in inventory. No pronominal entries or counts are synthesized.

`source-tables.json` saves exact conjugator 2.4.0 outputs for castellano, voseo and formal. Personal simple finite forms, both imperfect-subjunctive alternatives, commands and nonfinite principal parts are imported directly. Formal commands use the formal second-person source slot; vos uses the voseo second-person slot; vosotros uses castellano. Source hacer has both a personal and an impersonal defective assignment; both original results are retained. The latter supplies attested third-singular morphology for weather/time usage. The compact subjectless hacer cells use this morphology, with English weather examples such as “it is cold”; the complement frío is semantic context, not part of the verb inflection.

Compound forms are expanded deterministically from the imported participle and shared haber constructions inherited from the benchmark. Original full compound outputs are retained in the source tables for checking. The baseline rules and templates are copied into production with separate versions. Historical benchmark inputs are unchanged. The future stem is retained as a principal part even though the simple future/conditional forms are directly imported.

Learner meanings are attested by the separate `lexical-evidence.json`; its archive hash, original JSONL line hashes, exact sense IDs and source quotations distinguish evidence from locally authored English inflection and grammatical template decisions. The latter require independent review. Tener possession uses a habitual imperfect gloss rather than the unsuitable progressive “was having”; its age, sensation and obligation constructions are explicitly contextual. Hacer do/make selection is contextual. Subjectless absence for hablar/comer/vivir/tener is scoped to their personal lexical uses; an omitted/generic subject does not create impersonal morphology. Nosotros commands have “let us …!” glosses.

No models, external paid APIs or network access are used by the importer. The installed global TypeScript compiler requires Node16 module resolution in place of the source's deprecated node10 setting; compilation is into a temporary directory. Installed upstream fast-diff is resolved using NODE_PATH. The source tree is not modified. After import, production expansion requires saved JSON only and no compiler, Node or model service.

Initial local mechanical check: all five records expand with all 279 required uses, English contents present and no unresolved uses. This establishes mechanical completeness only. Review, acceptance and packaging are owned by the production runner and independent review work.

## Impersonal gloss wording correction

The 16 subjectless hacer glosses use an open complement, such as “it is … (weather)”, rather than supplying “cold” as though it were part of the bare verb's meaning. Spanish forms and the other four records remain unchanged. The weather construction is attested in the pinned Kaikki hacer entry, original JSONL line 2204, sense `en-hacer-es-verb-CxOq6Oeu`; its example hacer frío illustrates the construction without limiting the delivered gloss to that complement. Independent correction review is retained separately.
