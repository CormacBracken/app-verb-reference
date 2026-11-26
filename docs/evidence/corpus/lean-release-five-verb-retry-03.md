# Lean release five-verb retry 03: delimitar, tronar, acudir, instrumentalizar, precalentar

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Scope: frozen sample positions 16–20 (sampled/top stratum)
- Result: **all five reviewed; tronar’s displayed meaning corrected**

Reviewed the actual packaged records in `src/linguistic/production`, sampling a person in every displayed tense, infinitive/gerund/participle, commands, regional `vos` rows, short meaning, and the subjectless-slot representation. This is a bounded linguistic check, not an exhaustive cell audit.

| Verb | Result |
| --- | --- |
| **delimitar** (`es:entry-02857`) | “To delimit something (a boundary, area, or scope)” is supported by the dictionary sense. Checked `delimito`, `delimité`, `delimite`, `delimitás / delimitá`, and `delimitar / delimitando / delimitado`; WordReference confirms regular `-ar` forms. Selected use is transitive and has a grammatical subject. |
| **tronar** (`es:entry-10000`) | Checked `trueno / truena`, `troné / tronó`, `truene`, voseo `tronás / troná`, and `tronar / tronando / tronado`; WordReference confirms the `contar` stem-change pattern and other regional forms. The old short meaning selected only impersonal weather *tronar*, while the packaged paradigm exposed 263 personal forms. RAE-ASALE describes meteorological *tronar* as impersonal, while also documenting personal uses (including a person “thundering” when forcefully expressing themself); DEM documents further personal/intransitive and transitive senses. Updated the displayed meaning to “to thunder (impersonal weather); to make a thunderous noise”. The historical saved-decision artifact was left unchanged. The package has no separate subjectless cells and makes no absence claims about them. |
| **acudir** (`es:entry-00213`) | “To go or come to something; to attend something” matches the selected sense; its intransitive use takes a destination/event complement with `a`. Checked `acudo`, `acudí`, `acuda`, `acudís / acudí`, and `acudir / acudiendo / acudido`; WordReference agrees with regular `-ir` forms. No relevant regional or irregular error found. |
| **instrumentalizar** (`es:entry-06145`) | “To use something; to make use of something” is supported by dictionary definitions (often using a person or thing as a means to an end). Checked `instrumentalizo`, `instrumentalicé`, `instrumentalice`, `instrumentalizás / instrumentalizá`, and `instrumentalizar / instrumentalizando / instrumentalizado`; WordReference confirms the `cazar` spelling pattern. The short meaning could be more specific about using something as a means, but is not materially false. |
| **precalentar** (`es:entry-07511`) | The package has forms but no short meaning or English glosses, so there was no displayed meaning claim to assess. The sampled forms correctly follow *calentar*: stressed `e→ie` (`precaliento`, `precaliente`, `precalienta`), with `e` in unstressed `precalentamos` and voseo `precalentás / precalentá`; nonfinites `precalentar / precalentando / precalentado`. PONS identifies the `e→ie` pattern. No form error found. |

Regional cells match the displayed European and Latin American profiles; differences are the expected voseo endings and the expected retention of `e` in the unstressed syllables of *precalentar*. For the personal lexical uses, a dropped or generic subject does not create a dedicated subjectless lexical form. The weather use of *tronar* is impersonal; the package does not separately represent subjectless slots for it.

## Sources

- [WordReference conjugation: delimitar](https://www.wordreference.com/conj/esverbs.aspx?v=delimitar), [RAE Diccionario del estudiante: delimitar](https://temporalweb.asale.org/diccionario-estudiante/delimitar)
- [WordReference conjugation: tronar](https://www.wordreference.com/conj/esverbs.aspx?v=tronar), [RAE-ASALE Gramática, §41.5 (impersonal atmospheric verbs)](https://temporalweb.asale.org/gram%C3%A1tica/sintaxis/impersonales-no-reflejas-i-clases-de-oraciones-impersonales-verbos-impersonales-referidos-a-fen%C3%B3menos-atmosf%C3%A9ricos), [RAE Diccionario del estudiante: tronar](https://temporalweb.asale.org/diccionario-estudiante/tronar), [Diccionario del español de México: tronar](https://dem.colmex.mx/ver/tronar), [Cambridge: tronar](https://dictionary.cambridge.org/us/dictionary/spanish-english/tronar)
- [WordReference conjugation: acudir](https://www.wordreference.com/conj/esverbs.aspx?v=acudir), [RAE-ASALE DLE: acudir](https://dle.rae.es/acudir)
- [WordReference conjugation: instrumentalizar](https://www.wordreference.com/conj/esverbs.aspx?v=instrumentalizar), [Diccionarios.com: instrumentalizar](https://www.diccionarios.com/diccionario/espanol/instrumentalizar)
- [PONS: precalentar](https://es.pons.com/traducci%C3%B3n/espa%C3%B1ol-portugu%C3%A9s/precalentar)

## Limits and follow-up

These five entries do not establish accuracy elsewhere in the corpus. `precalentar` lacks displayed English glosses in its packaged content. `tronar`’s short-meaning correction is recorded in `corpus/lean/form-only.json`; the historical decision file is unchanged. Its missing subjectless slots are a coverage limitation, not established absence claims; the ticket does not require inventing such claims to complete this inspection.
