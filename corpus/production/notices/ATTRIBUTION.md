# Source attribution and licenses

These sources are development inputs. Their presence or an exact lemma match does
not constitute morphological, semantic, or independent linguistic approval.
`sources.json` pins local content bytes; `matches.json` preserves inventory order,
identities, native counts, source lines and the separate 108-row quarantine.

## Conjugate-esp

@jirimracek/conjugate-esp, package version 2.4.0, by Jiri Mracek and Automation
Controls & Engineering, Colorado LLC. Source:
https://github.com/jirimracek/conjugate-esp . The full upstream MIT notice is
retained in `conjugate-esp-MIT.txt`. The manifest hashes all supplied source,
configuration and documentation files, excluding node_modules, generated dist and
.git metadata. The upstream directory is not a separate Git checkout: the enclosing
application commit must not be described as its upstream revision. No upstream
files are changed by the pinning command.

## FreeDict Spanish–English

Spanish-English FreeDict Dictionary 0.3.1, published 2019-04-30, copyright
1999–2019 various authors. Generated from Ergane; header contributors include
Tom Green, Sebastian Humenda, Piotr Bański, Michael Bunk and Horst Eyermann.
Original source archive:
https://download.freedict.org/dictionaries/spa-eng/0.3.1/freedict-spa-eng-0.3.1.src.tar.xz

The archive's TEI header expressly licenses the dictionary under GNU GPL version 2
or any later version. Its complete supplied COPYING text is retained in
`freedict-COPYING.txt`; the complete original TEI header is retained in
`freedict-tei-header.xml`. These preserved notices accompany any retained source
extracts; source pinning alone does not bundle dictionary translations into the app.

## Kaikki / Wiktionary

English Wiktionary contributors; structured extraction by Tatu Ylonen /
Wiktextract, distributed by https://kaikki.org/dictionary/Spanish/ . Article-level
attribution is available through `https://en.wiktionary.org/wiki/<lemma>` and its
page history. Retain entry/source links when deriving lexical records. Text is
available under Creative Commons Attribution-ShareAlike 4.0 and GNU Free
Documentation License, subject to entry-specific exceptions:
https://en.wiktionary.org/wiki/Wiktionary:Copyrights
https://creativecommons.org/licenses/by-sa/4.0/
https://www.gnu.org/licenses/fdl-1.3.html

The supplied compressed archive is pinned by exact byte hash. No original
retrieval date, dump revision or extractor revision accompanied this local file;
these fields remain unknown. The live Kaikki page's current extraction timestamp
must not be assigned retrospectively to the local archive. This uncertainty is
explicit provenance, not a verified snapshot date. No source changes are made.

## CORPES frequency inventory

Real Academia Española and Asociación de Academias de la Lengua Española,
CORPES XXI frequency dictionary:
https://www.rae.es/corpes/assets/rae/files/corpes/diccionario_frecuencias_corpes_alfa.tsv

The retained inventory records retrieval on 2026-11-18, original source SHA-256,
and source-header license CC BY-SA 4.0:
https://creativecommons.org/licenses/by-sa/4.0/ . The saved inventory derives
single-infinitive verbal labels, sorts by descending native frequency and then
Unicode lemma order, and retains excluded labels separately in quarantine.
Matching adds source references without changing measured counts or identities.

## Reproduction

From app/: `python3 -m tooling.production.sources`. Matching uses exact,
case-sensitive Unicode dictionary-key membership with no stemming, normalization,
pronominal stripping, redistribution of counts, or inferred entries. This
reproduces **7,073 exact matches and 3,218 source gaps across 10,291 entries**;
there is no discrepancy from the inspected totals. A gap means absent from the
pinned conjugator dictionary, never grammatical absence or inventory exclusion.
The 108 quarantined labels stay outside this match denominator and are copied
unchanged into the saved map. Neither archive nor node_modules is copied into
production artifacts.
