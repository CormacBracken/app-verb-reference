# Lean release five-verb retry: percutir, ensañar, supervisar, sumar, apropiar

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Scope: next five frozen sample verbs after pivotar, estigmatizar, atrofiar, desanimar and ayunar
- Result: **all five reviewed; apropiar gloss corrected and the production bundle rebuilt**

## Evidence and findings

Reviewed the actual production records and short English meanings, sampling a person in each displayed tense, the infinitive/gerund/participle, commands, relevant `vos` rows, and subjectless-slot explanations. This is a bounded sample rather than an exhaustive cell audit.

| Verb | Result |
| --- | --- |
| **percutir** (`es:entry-07242`) | Forms follow the regular `-ir` pattern: present `percuto`, preterite `percutí`, subjunctive `percuta`, `vos` present `percutís` and command `percutí`; nonfinites `percutir / percutiendo / percutido`. WordReference reports the same conjugation; the Mexican Academy dictionary gives the intransitive “golpear” sense, while the RAE student dictionary supports the selected transitive “strike something” short meaning. No relevant irregularity or regional error found. |
| **ensañar** (`es:entry-04772`) | The production entry exists. Forms are regular `-ar`: `ensaño`, `ensañé`, `ensañe`, `vos ensañás / ensañá`; nonfinites `ensañar / ensañando / ensañado`. The short meaning “irritate someone” matches the transitive dictionary sense. The commonly encountered pronominal `ensañarse` is a separate subject-bearing construction, not a dedicated subjectless paradigm. The frozen benchmark result file is empty, so that snapshot itself remains incomplete; it was not used as the production source under review. |
| **supervisar** (`es:entry-09592`) | Regular `-ar` forms (`superviso`, `supervisé`, `supervise`, `vos supervisás / supervisá`) and nonfinites `supervisar / supervisando / supervisado` agree with WordReference. The selected transitive meaning “supervise someone or something” matches the Diccionario del español de México. No relevant irregularity or regional error found. |
| **sumar** (`es:entry-09549`) | Regular `-ar` forms (`sumo`, `sumé`, `sume`, `vos sumás / sumá`) and nonfinites `sumar / sumando / sumado` agree with WordReference. RAE student dictionary supports adding and totaling quantities, matching “to add numbers; add up.” Optional voseo subjunctive `sumés` is listed by WordReference but omitted by the single-form corpus; this is not an error. Pronominal `sumarse` is a separate use. |
| **apropiar** (`es:entry-00797`) | Forms follow the `cambiar` pattern: `apropio`, `apropié`, `apropie`, `vos apropiás / apropiá`; nonfinites `apropiar / apropiando / apropiado` agree with WordReference. The old short meaning “to give or bestow something to someone” was unsupported and materially misleading. Cambridge and Larousse support nonpronominal *apropiar (a)* as “adapt (to)”; the production gloss, English inflections, command gloss overrides and construction restriction are corrected to “adapt something to something.” Reflexive *apropiarse de* “take as one’s own” is explicitly excluded from the selected nonreflexive use. Optional voseo subjunctive `apropiés` is omitted, not an error. |

For these selected uses, the absence explanation is reasonable: each lexical use has a grammatical subject, whether the verb is transitive or intransitive. The frequent pronominal `ensañarse` and `sumarse` uses also retain grammatical subjects with agreeing clitics. A possible generic impersonal-*se* sentence is a construction, not a dedicated subjectless lexical form; no claim is made that such sentences are impossible.

## Sources

- [RAE Diccionario del estudiante: percutir](https://temporalweb.asale.org/diccionario-estudiante/percutir) and [Diccionario del español de México: percutir](https://dem.colmex.mx/ver/percutir)
- [WordReference conjugation: percutir](https://www.wordreference.com/conj/esverbs.aspx?v=percutir)
- [WordReference conjugation: ensañar](https://www.wordreference.com/conj/esverbs.aspx?v=ensañar) and [definition: ensañarse / ensañar](https://www.wordreference.com/definicion/ensañarse)
- [WordReference conjugation: supervisar](https://www.wordreference.com/conj/esverbs.aspx?v=supervisar) and [Diccionario del español de México: supervisar](https://dem.colmex.mx/ver/supervisar)
- [WordReference conjugation: sumar](https://www.wordreference.com/conj/esverbs.aspx?v=sumar) and [RAE Diccionario del estudiante: sumar](https://temporalweb.asale.org/diccionario-estudiante/sumar)
- [WordReference conjugation: apropiar](https://www.wordreference.com/conj/esverbs.aspx?v=apropiar), [Cambridge: apropiar](https://dictionary.cambridge.org/dictionary/spanish-english/apropiar), and [Larousse: apropiar](https://www.larousse.fr/dictionnaires/spanisch-franzosisch/apropiar/162693)

## Validation and limits

The source correction is in `corpus/production/lexicon.json`; its candidate hash and short meaning were refreshed in `corpus/lean/full.json`. `npm run prepare:corpus` successfully rebuilt and validated 10,291 entries, including the corrected catalogue meaning and generated glosses. Typechecking, the three app test files, and all 94 Python corpus tests passed. No other production rows were changed.
