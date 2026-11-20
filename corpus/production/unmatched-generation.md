# Small unmatched source-gap batch

Generation worker: GPT-6.1 Sol, low effort, bounded to three identities. This is generation and extraction evidence, not linguistic approval. No paid API, push, or remote sync occurred. Account token/cost measurements are unavailable.

| Identity | Lemma | CORPES count | Gap pattern |
| --- | --- | ---: | --- |
| es:entry-06797 | monitorear | 1859 | Regular -ear lexical omission |
| es:entry-09922 | trasmitir | 1139 | Accepted spelling variant, regular -ir |
| es:entry-08871 | reubicar | 795 | -car c/qu spelling alternation |

All three were verified as unmatched against saved matches.json; identities and counts remain independent of any related spelling. The local pinned Kaikki archive was consulted first. `unmatched-source-evidence.json` preserves the original verb entries and full extracted tables, original decompressed line SHA-256 including newline, archive SHA-256, article URLs, attribution and existing license notice. Archive date and original dump/extractor revisions are unknown. The local tables attest monitoreo/monitoreé, trasmito/trasmití, and reubico/reubiqué, among other forms.

Additional primary dictionary evidence consulted during generation: [RAE/ASALE estudiante transmitir](https://temporalweb.asale.org/diccionario-estudiante/transmitir) confirms the accepted trasmitir spelling and transmit/pass-on sense; [El Colegio de México, monitorear](https://dem.colmex.mx/ver/monitorear) describes observation/checking of activity; [Academia Dominicana de la Lengua, reubicar](https://academia.org.do/2013/01/21/por-que-las-palabras-reubicar-y-recolocar-no-estan-en-el-diccionario-de-la-rae/) explains that productive re- derivatives can exist even when absent from a finite dictionary. Accessed 2026-11-20 through search results; these are supporting lexical claims, not evidence of every expanded form.

`unmatched-assignments.json` contains explicit assignments and complete compact lexical records. All three assignments are conservatively labeled **inferred**: the saved source tables attest forms, but the chosen compact paradigms, shared-rule expansion, profile normalization, learner scope, and English forms are authored decisions rather than assignments imported from conjugate-esp. This prevents local form evidence from being misrepresented as a source-imported conjugator assignment. Reubicar explicitly overrides the c/qu-sensitive preterite yo, present subjunctive and formal/nosotros commands. Remaining regular forms and compounds use the existing shared rule contract. Negative commands derive from the corrected present subjunctive.

Both profiles use the existing shared present-subjunctive convention: the Rioplatense profile selects unaccented tuteante forms (monitorees, trasmitas, reubiques), rather than importing every accented vos-form alternative in the local dictionary tables. Voseo present and affirmative commands retain their regional endings. Independent review must check that explicit choice along with diagnostic forms, restrictions and English content.

The selected transitive meanings have grammatical subjects; no dedicated subjectless impersonal use is asserted. No missing source data is treated as grammatical absence, no new pronominal identity is added, and no frequency is merged. Explicit nosotros command glosses preserve hortative meaning. The adapter refuses unsupported or absent assignments and merges only the selected identities while preserving unrelated records.

Reproduce the compact input merge with `python -m tooling.production.unmatched`; rebuild from the saved inputs using `python -m tooling.production corpus/production /tmp/verb-unmatched-rebuild`. The source archive is development evidence, not an offline rebuild dependency. Review and integration results belong to their separately saved artifacts; this document makes no completion or approval claim.
