"""Reproduce two restricted lexical records from saved pinned source tables.

Run ``python -m tooling.production.restricted`` from app/. Existing unrelated
records are preserved verbatim. No downloads, model calls, or review writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tooling.corpus.common import read
from tooling.production.importer import CATEGORIES, SUBJECTS

LEMMAS = ('arrepentirse', 'llover')
ENGLISH_KEYS = ('base', 'third', 'past', 'participle', 'gerund')
PERSONAL_SCOPE = (
    'Figurative or literary: shower something down; first and second persons '
    'imply personification or literary transitive use. For ordinary weather, '
    'use the subjectless third-person singular.'
)

COMMAND_SLOTS = (('tu', 'castellano', 1), ('vos', 'voseo', 1),
                 ('usted', 'formal', 1), ('nosotros', 'castellano', 3),
                 ('vosotros', 'castellano', 4), ('ustedes', 'formal', 4))


def _source(regions: dict, region: str) -> dict:
    matches = [item for item in regions[region] if not item['info'].get('defective')]
    if len(matches) != 1:
        raise ValueError(f'{region}: expected one nondefective source table')
    return matches[0]['conjugation']


def _bare_finite(value: str, pronominal: bool) -> str:
    if value == '-':
        raise ValueError('Missing source field requires a recorded inference, never absence')
    if not pronominal:
        return value
    prefix, bare = value.split(' ', 1)
    if prefix not in ('me', 'te', 'se', 'nos', 'os'):
        raise ValueError('Unexpected source clitic')
    return bare


def generate_records(root: Path) -> list[dict]:
    tables = read(root / 'corpus/production/restricted-source-tables.json')
    inventory = {e['lemma']: e for e in read(root / 'corpus/inventory.json')['entries']}
    requirements = read(root / 'corpus/requirements.json')['build']['requiredUses']
    definitions = root / 'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
    assignments = read(definitions)
    records = []
    for lemma in LEMMAS:
        pronominal = lemma == 'arrepentirse'
        regions = tables[lemma]
        table = _source(regions, 'castellano')
        forms = {}
        for category, (mood, *keys) in CATEGORIES.items():
            forms[category] = {
                subject: [_bare_finite(table[mood][key][i], pronominal) for key in keys]
                for i, subject in enumerate(SUBJECTS)
            }
            forms[category]['vos'] = [
                _bare_finite(_source(regions, 'voseo')[mood][key][1], pronominal)
                for key in keys
            ]
        if pronominal:
            # Source commands are final clitic surfaces. Bare normalization is a
            # recorded inference; compare regenerated commands to those surfaces.
            forms['affirmative-command'] = {
                key: [value] for key, value in {
                    'tu': 'arrepiente', 'vos': 'arrepentí', 'usted': 'arrepienta',
                    'nosotros': 'arrepintamos', 'vosotros': 'arrepentid',
                    'ustedes': 'arrepientan',
                }.items()
            }
        else:
            forms['affirmative-command'] = {
                subject: [_source(regions, region)['Imperativo']['Afirmativo'][i]]
                for subject, region, i in COMMAND_SLOTS
            }
        forms['negative-command'] = {}
        for subject, region, i in COMMAND_SLOTS:
            source = _source(regions, region)['Imperativo']['Negativo'][i]
            if not source.startswith('no '):
                raise ValueError('Missing negative command requires explicit inference')
            forms['negative-command'][subject] = ['no ' + _bare_finite(source[3:], pronominal)]
        bare = 'arrepentir' if pronominal else lemma
        gerund = 'arrepintiendo' if pronominal else table['Impersonal']['Gerundio']
        participle = table['Impersonal']['Participio']
        forms.update(infinitive=[bare], gerund=[gerund], participle=[participle])
        english = dict(zip(ENGLISH_KEYS, ('repent', 'repents', 'repented', 'repented', 'repenting')
                           if pronominal else ('shower … down', 'showers … down', 'showered … down', 'showered … down', 'showering … down')))
        record = {
            'entry_id': inventory[lemma]['id'], 'lemma': lemma,
            'version': 'production-restricted-lexical-1', 'base_lemma': bare,
            'pronominal': pronominal, 'paradigm': 'regular-' + bare[-2:],
            'english': english,
            'principal_parts': {'gerund': gerund, 'participle': participle,
                                'future_stem': bare},
            'forms': forms, 'overrides': {}, 'gloss_overrides': {},
            'senses': ([{'id': 'repent', 'meaning': 'to repent; to regret what one has done'}]
                       if pronominal else [
                           {'id': 'weather', 'meaning': 'to rain (subjectless weather use)'},
                           {'id': 'figurative', 'meaning': 'to fall or arrive abundantly; to shower something down (figurative or literary personal use)'},
                       ]),
            'usage_restrictions': ([
                'Pronominal: the person of the clitic agrees with the subject. Usually arrepentirse de algo or de haber hecho algo; English repent/regret does not require a reflexive pronoun.',
            ] if pronominal else [PERSONAL_SCOPE]),
            'status': 'ready_for_independent_review', 'unresolved': [],
            'provenance': {
                'kind': 'source_attested_with_recorded_normalization_inference' if pronominal else 'source_attested',
                'source_assignments_imported': True, 'source_id': 'conjugate-esp',
                'source_version': '2.4.0', 'assignment_key': lemma,
                'assignment': assignments[lemma],
                'definitions_sha256': hashlib.sha256(definitions.read_bytes()).hexdigest(),
                'orthography': '2010', 'regions': ['castellano', 'voseo', 'formal'],
                'evidence': 'corpus/production/restricted-source-tables.json#' + lemma,
                'lexical_evidence': 'corpus/production/restricted-source-evidence.json#' + lemma,
                'lexical_decisions': 'Locally authored English meanings and usage scope; independent review required.',
                'inferences': ([{
                    'scope': ['forms.affirmative-command', 'forms.gerund', 'base_lemma'],
                    'reason': 'The source supplies clitic-bearing surface forms rather than the bare fields required by expansion. Bare commands, infinitive and gerund are normalized from those surfaces; no source dash is interpreted as absence.',
                    'method': 'Strip proclitics from finite forms; normalize arrepentirse/arrepintiéndose and affirmative enclitic commands to arrepentir/arrepintiendo and the listed bare commands. Expansion must reproduce all source surface forms.',
                    'review_required': True,
                    'review_focus': 'Independent check of bare normalization, stem alternation, clitic placement, stress and nosotros/vosotros consonant deletion, including arrepiéntete, arrepentite, arrepintámonos and arrepentíos.',
                }] if pronominal else []),
            },
        }
        for use in requirements:
            category = use['categoryId'].split(':')[-1]
            subject = use.get('subjectId', '').split(':')[-1]
            if subject == 'nosotros' and category in ('affirmative-command', 'negative-command'):
                record['gloss_overrides'][use['useId']] = [
                    'let us ' + ('not ' if category == 'negative-command' else '') + english['base'] + '!'
                ]
        if pronominal:
            record['impersonal'] = {
                'kind': 'absence',
                'explanation': 'Repenting has a grammatical subject, with a matching pronominal clitic; this entry has no dedicated subjectless impersonal use. An omitted or generic subject still counts as a subject.',
            }
        else:
            record['impersonal'] = {'kind': 'weather', 'english': dict(zip(ENGLISH_KEYS, ('rain', 'rains', 'rained', 'rained', 'raining')))}
            record['personal_usage'] = {'kind': 'figurative', 'explanation': PERSONAL_SCOPE}
            nonfinite = {
                'infinitive': 'to rain (weather); to fall or arrive abundantly, or shower something down (figurative or literary)',
                'gerund': 'raining (weather); falling or arriving abundantly, or showering something down (figurative or literary)',
                'participle': 'rained (weather); fallen or arrived abundantly, or showered down (figurative or literary)',
                'compound-infinitive': 'to have rained (weather); to have fallen or arrived abundantly, or showered something down (figurative or literary)',
                'compound-gerund': 'having rained (weather); having fallen or arrived abundantly, or showered something down (figurative or literary)',
            }
            for use in requirements:
                category = use['categoryId'].split(':')[-1]
                if category in nonfinite:
                    record['gloss_overrides'][use['useId']] = [nonfinite[category]]
        records.append(record)
    return records


def build_inputs(root: Path) -> list[dict]:
    path = root / 'corpus/production/lexicon.json'
    lexicon = read(path)
    records = generate_records(root)
    additions = {record['entry_id']: record for record in records}
    # Replace only these identities, preserving every unrelated record and order.
    merged = [additions.pop(record['entry_id'], record) for record in lexicon['records']]
    merged.extend(additions.values())
    path.write_text(json.dumps({**lexicon, 'records': merged}, ensure_ascii=False, indent=2) + '\n')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    print({'generated': [r['lemma'] for r in build_inputs(args.root)]})
