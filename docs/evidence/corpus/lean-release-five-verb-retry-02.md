# Lean release five-verb retry 02: estorbar, litigar, discernir, pinchar, coincidir

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Scope: frozen sample positions 11–15 (sampled/top stratum)
- Result: **all five reviewed; no confirmed serious error or systemic defect**

Reviewed each packaged record in `src/linguistic/production`, sampling a person in every displayed tense, infinitive/gerund/participle, commands, regional `vos` rows, short meaning, and the subjectless-slot representation. This is a bounded linguistic check, not a cell-by-cell or corpus-wide accuracy claim.

| Verb | Result |
| --- | --- |
| **estorbar** (`es:entry-05175`) | The selected transitive meaning “to obstruct, hinder, or impede something” is supported by the RAE student dictionary’s obstacle/impediment sense. Regular `-ar` forms checked (`estorbo`, `estorbé`, `estorbe`, `estorbá`; `estorbar / estorbando / estorbado`) agree with WordReference. Other senses such as annoy/bother and “be in the way” are correctly identified as outside the selected gloss. The 16 omitted subjectless cells are appropriate for this selected use, which has a grammatical subject. |
| **litigar** (`es:entry-06443`) | Legal gloss “to litigate; to take legal action” is supported by dictionary usage. Checked `litigo`, spelling-change `litigué`, `litigue`, `litigá`, and nonfinites `litigar / litigando / litigado`; WordReference agrees. Its optional voseo subjunctive `litigués` is not represented, but the corpus selects one form and this omission is not an error. The selected personal legal use has a subject; no dedicated subjectless lexical form applies. |
| **discernir** (`es:entry-04022`) | “To discern” is supported by the RAE/ASALE dictionary entry for distinguishing one thing from another. The actual packaged forms check out against WordReference: stem-changing `discierno / discierna`, unchanged `discerní / discernió`, voseo `discernís / discerní`, and `discernir / discerniendo / discernido`. It has no dedicated subjectless use in the selected meaning. The production gloss cells are empty in this packaged snapshot, so only the catalogue short meaning was assessable. |
| **pinchar** (`es:entry-07339`) | Selected physical meaning “to puncture, prick, or pierce something” is supported by the dictionary entry. Checked `pincho`, orthographic `pinché`, `pinche`, `pinchá`, and `pinchar / pinchando / pinchado`; WordReference agrees. Other computing and colloquial senses are outside the stated physical sense. The selected transitive use has a grammatical subject. |
| **coincidir** (`es:entry-02191`) | “To coincide” is supported by the dictionary senses “fit/match,” “agree,” and “happen at the same time”; it is intransitive and commonly takes `con` for the compared person/thing. Checked `coincido`, `coincidí`, `coincida`, `coincidís`, command `coincidí`, and `coincidir / coincidiendo / coincidido`; forms follow the regular `-ir` pattern. The use is personal; no dedicated subjectless form applies. |

All checked regional cells agree between the European and Latin American profiles except for the expected use of `vos` in the Latin American profile. Where the packaged record carries the standard 16-cell absence metadata, it explains that the selected lexical use has a grammatical subject; this does not treat impersonal *se* or a dropped/generic subject as a separate lexical form. For `discernir`, the packaged record omits the 16 subjectless cells without a separate explanation in the rendered content; the selected sense is personal, so no contrary absence claim is made.

## Sources

- [RAE Diccionario del estudiante: estorbar](https://temporalweb.asale.org/diccionario-estudiante/estorbar), [WordReference conjugation: estorbar](https://www.wordreference.com/conj/esverbs.aspx?v=estorbar)
- [WordReference conjugation: litigar](https://www.wordreference.com/conj/esverbs.aspx?v=litigar), [WordReference definition: litigar](https://www.wordreference.com/definicion/litigar)
- [RAE-ASALE DLE: discernir](https://dle.rae.es/discernir), [WordReference conjugation: discernir](https://www.wordreference.com/conj/esverbs.aspx?v=discernir)
- [RAE Diccionario del estudiante: pinchar](https://temporalweb.asale.org/diccionario-estudiante/pinchar), [WordReference conjugation: pinchar](https://www.wordreference.com/conj/esverbs.aspx?v=pinchar)
- [WordReference definition: coincidir](https://www.wordreference.com/definicion/coincidir), [WordReference conjugation: coincidir](https://www.wordreference.com/conj/esverbs.aspx?v=coincidir)

## Limits

This report covers five frozen top-stratum entries only. It does not establish accuracy outside these entries. The empty rendered gloss cells for `discernir` mean its locally supplied short meaning was checked against a dictionary sense, but no per-cell English gloss claim could be checked.
