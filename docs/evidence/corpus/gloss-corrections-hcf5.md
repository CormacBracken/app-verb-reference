# Reviewed lexical gloss corrections: app-hcf.5

The authoritative input is `gloss-audit-hcf3-aligned.csv`: column D contains
1,783 approved entry meanings and nine blanks. The nine blank entries are
excluded by `corpus/lean/excluded.json`. The remaining meanings and English
inflections are recorded in `corpus/lean/gloss-corrections.json`, together with
the source CSV's SHA-256. The full-corpus builder applies these decisions to the
merged source records before expansion; it leaves the source paradigms intact.
The offline packager applies the same decisions and checks the resulting hashes.

The first semicolon-separated meaning supplies each set of English forms. Two
CSV entries use a comma between alternatives; their first comma-separated
meaning is used. English *must* has no complete nonfinite or inflected
paradigm, so *have to* supplies the forms for **deber**. Forms were generated
from existing corpus inflections and regular patterns, with corrections for
irregular and sense-dependent cases such as **lagrimear** (*teared up*) and
**anillar** (*ringed*). This is not an independent linguistic review of every
generated form.

Existing sense-specific overrides remain in place. The nonfinite **llover**
overrides now use *rain*, while its figurative command and subjectless weather
uses remain available. **Poder** retains its subject-specific and impersonal
overrides; its entry meaning is the approved `to be able to; to be possible`.
The existing **hacer** entry meaning remains `to do; to make`. Routine
first-person plural command overrides are updated to the selected base, while
the generator handles English *be*, negative meanings and reflexive agreement.
