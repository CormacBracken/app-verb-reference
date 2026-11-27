# Bounded linguistic release check: frozen 100-verb sample

- Date: 2026-11-26
- Ticket: `app-ss7.10`
- Frozen sample SHA-256: `5d603da0d37189ff22592839e58ab5f21e66f7f2ec4eed9bad934d02b0278928`
- Result: **bounded inspection complete; no confirmed systemic defect remains**

This report closes out the bounded review of the frozen sample. The first 75 entries are the frequency-stratified cohort; the final 25 are the separately selected challenge cohort. The inspection sampled infinitives and other nonfinites, representative cells in each displayed tense, regional rows and commands where relevant, short meanings, and explicit subjectless-use cells. It does not claim that every form in the entire corpus has been independently checked.

## Frequency-stratified entries (positions 1–75)

The reviewed positions and detailed evidence are recorded in these batch reports:

| Positions | Evidence |
| --- | --- |
| 1–5 | [pivotar](lean-release-pivotar-retry.md), [estigmatizar](lean-release-estigmatizar-retry.md), and [atrofiar, desanimar, ayunar](lean-release-three-verb-retry.md) |
| 6–10 | [percutir, ensañar, supervisar, sumar, apropiar](lean-release-five-verb-retry.md) |
| 11–15 | [estorbar, litigar, discernir, pinchar, coincidir](lean-release-five-verb-retry-02.md) |
| 16–20 | [delimitar, tronar, acudir, instrumentalizar, precalentar](lean-release-five-verb-retry-03.md) |
| 21–25 | [abundar, preseleccionar, cooperar, entregar, rumorear](lean-release-five-verb-retry-04.md) |
| 26–30 | [desprecintar, timbear, asaetear, automarginar, bestializarse](lean-release-five-verb-retry-05.md) |
| 31–35 | [endiñar, chisporrotear, eslabonar, itinerar, subrogar](lean-release-five-verb-retry-08.md), with supplemental gloss review in [the follow-up](lean-release-endinar-saber-gloss-retry.md) |
| 36–40 | [abroquelar, editorializar, autofecundar, ennegrecer, canibalizar](lean-release-five-verb-retry-09.md) |
| 41–45 | [desagraviar, curilear, reabsorber, romanar, autoatentar](lean-release-five-verb-retry-10.md) |
| 46–50 | [reenganchar, autocompletar, protruir, autogobernar, señorear](lean-release-five-verb-retry-11.md) |
| 51–55 | [interpenetrar, espiritar, rutilar, anser, contraevidenciar](lean-release-five-verb-retry-12.md) |
| 56–60 | [sobrexceder, curucutear, incobrar, ociar, distrinar](lean-release-five-verb-retry-13.md) |
| 61–65 | [alagartarse, orificar, reescolarizar, paramitigar, inconar](lean-release-five-verb-retry-14.md) |
| 66–70 | [retostar, autoheredar, fantasmear, nasalizar, alambicar](lean-release-five-verb-retry-15.md) |
| 71–75 | [autoarbitrar, descolectivizar, enjaezar, coextruir, listonar](lean-release-five-verb-retry-16.md) |

## Challenge entries (positions 76–100)

| Positions | Evidence |
| --- | --- |
| 76–80 | [ser, arrepentirse, llover, hablar, comer](lean-release-five-verb-retry-17.md) |
| 81–85 | [vivir, tener, estar, poder, hacer](lean-release-five-verb-retry-18.md) |
| 86–90 | [haber, decir, dar, ir, ver](lean-release-five-verb-retry-19.md) |
| 91–95 | [querer, seguir, saber, poner, conocer](lean-release-five-verb-retry-20.md), with supplemental gloss review in [the follow-up](lean-release-endinar-saber-gloss-retry.md) |
| 96–100 | [dormir, pedir, jugar, buscar, leer](lean-release-five-verb-retry-21.md) |

The detailed reports cite the references used for each verb. Checks used RAE/ASALE dictionaries and grammar (including the NGLE), regional dictionaries, established conjugation references, and the pinned *conjugate-esp* 2.4.0 source tables where applicable. Examples include RAE/ASALE NGLE 41.6p–q for subjectless time/weather constructions and NGLE 42.2.2e–f plus DPD *poder* 3 for the sense-specific command discussion. A reference's silence was not treated as proof of absence. Absence cells were assessed for the selected sense and construction; subject-bearing generic subjects and productive impersonal-*se* constructions were kept distinct from dedicated subjectless lexical forms.

## Findings and disposition

The review corrected the misleading *apropiar* sense/gloss and *tronar* meaning, and added bounded meanings and English cell mappings for sampled records where a clear sense and inflection mapping were available. Follow-up work selected the RAE-supported colloquial “hit someone” sense for *endiñar* and supplied stative-aware *saber* glosses, with non-progressive imperfect overrides. For *anser*, the unsupported regular-fallback paradigm was suppressed after checking historical and lexical references; it was subsequently removed from the delivered catalogue. These are entry-specific corrections, not evidence of a corpus-wide defect. No related systemic form-generation failure was found, so the ticket's repeat-five recheck rule was not triggered.

The review checked the candidates for all 100 frozen identities. After review, at the user's request, *distrinar*, *paramitigar*, and *autoheredar* were removed from the delivered catalogue; their identities remain in the historical frozen sample. *Haber* now displays “to have (auxiliary)” and uses English forms of “have” for its displayed cells. *Endiñar* uses the “hit someone” sense, and *saber* has non-progressive imperfect glosses. *Anser* was subsequently removed from the delivered catalogue.

## Stopping rule and limits

The frozen 100-entry review is complete, its identity/hash check passes, all identified serious or systemic errors were addressed, and no unresolved systemic defect appeared in the bounded sample. The explicit per-verb limits above remain visible. This closes the bounded linguistic review only; it is not a corpus-wide accuracy claim or distribution authorization.
