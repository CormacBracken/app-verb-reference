# Bounded recovery batch generation

This is generation evidence, not independent approval. GPT-6.1 Sol, low effort,
produced three compact lexical records for `app-5u1.2.2.3`: cantar
(`es:entry-01828`), bailar (`es:entry-01525`) and beber (`es:entry-01588`). The
records are appended in pinned frequency order, after the unchanged earlier seven.
The full 10,291-entry inventory, its IDs, counts and order remain unchanged.

From `app/`, reproduce offline with:

```sh
python corpus/production/recovery-generation.py
python -m tooling.production corpus/production /tmp/recovery-generation-run
```

The generator reads the exact inventory matches and pinned conjugate-esp 2.4.0
source adapter. `recovery-source-tables.json` retains its unmodified output for
castellano, voseo and formal, including original complete results. Cantar and
bailar have source assignment hablar; beber has temer. Simple finite forms, both
imperfect subjunctives, nonfinite forms and commands are directly extracted.
Shared saved constructions expand compounds from the attested participles;
source compound tables remain available for independent comparison. No source
missing marker becomes grammatical absence.

`recovery-source-evidence.json` retains original dictionary entries and selected
sense 0 unmodified, plus archive and original JSONL line hashes. The pinned
Kaikki archive hash is verified against sources.json before extraction; its dump
revision and download date remain unknown. The exact selected meanings are
“to sing”, “to dance” and “to drink”. The narrow learner core omits unrelated
figurative dictionary senses. English lexical forms are locally authored:
sing/sings/sang/sung/singing, dance/dances/danced/danced/dancing, and
drink/drinks/drank/drunk/drinking. Personal lexical uses retain explicit
subjectless absence explanations; omitted and generic subjects remain personal.
All four required regional nosotros command overrides per entry use “let us
sing/dance/drink!” or “let us not sing/dance/drink!”.

The generator writes no reviews and makes no network or model-service calls.
It reads the pinned dictionary archive without modifying corpus/lexicon/.
`recovery-generation-records.json` duplicates the exact three generated records
for bounded inspection. Existing reviews and checked-in outputs are untouched.

The generation runner check in `/tmp/recovery-generation-run` rendered all 279
uses for each new entry: morphology and English content complete, no mechanical
errors, no unresolved or lexical-unresolved uses. Each remains review-required,
with its lexical unit missing independent approval. Generation completeness is
not linguistic certification or full-inventory completion. The runner snapshot
reported ten morphologically and English-complete entries, 10,281 missing lexical
inputs and six usable entries; concurrent runner changes invalidate llover's
runner-bound review, independently of this new batch.
