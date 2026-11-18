"""Import the pinned, user-supplied CORPES snapshot; never download it implicitly."""
from pathlib import Path
import importlib.util
import re
from .common import require

_spec = importlib.util.spec_from_file_location('inspect_corpes', Path(__file__).parents[2] / 'research/inspect_corpes.py')
_inspector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_inspector)
SOURCE_HASH = _inspector.EXPECTED_SHA256


def import_source(path, previous=None):
    evidence = _inspector.inspect(Path(path))  # Hash, header, duplicates and detail sums.
    require(evidence['verb_lemma_rows'] == 10399 and evidence['single_infinitive_shape_candidates'] == 10291
            and evidence['pronominal_shape_lemmas'] == 285 and evidence['shape_rejected'] == 108,
            'Pinned inspection counts changed')
    old = {} if previous is None else {x['lemma']: x['id'] for x in previous['entries']}
    require(len(set(old.values())) == len(old), 'Duplicate retained entry ID')
    next_id = max([int(x.split('-')[-1]) for x in old.values()] or [0]) + 1
    records, quarantine = [], []
    for number, line in enumerate(Path(path).read_text().splitlines()[3:], 4):
        row = [x.strip() for x in line.split('\t')]
        if len(row) != 9 or not row[2] or row[3] or row[4] != 'V':
            continue
        lemma, count = row[2], int(row[5])
        if not _inspector.INFINITIVE.fullmatch(lemma):
            quarantine.append({'lemma': lemma, 'count': count, 'line': number,
                               'reason': 'grouped-label' if '|' in lemma else 'not-single-infinitive'})
            continue
        records.append({'lemma': lemma, 'count': count, 'line': number})
    # First assignment uses Unicode codepoint order, never frequency or a folded label.
    for record in sorted(records, key=lambda x: x['lemma']):
        if record['lemma'] not in old:
            old[record['lemma']] = f'es:entry-{next_id:05d}'
            next_id += 1
        record['id'] = old[record['lemma']]
    records.sort(key=lambda x: (-x['count'], x['lemma']))
    return {'schemaVersion': 1, 'source': {'sha256': SOURCE_HASH, 'downloadDate': '2026-11-18',
            'notice': 'CORPES frequency dictionary; source header: CC BY-SA 4.0',
            'url': 'https://www.rae.es/corpes/assets/rae/files/corpes/diccionario_frecuencias_corpes_alfa.tsv',
            'order': 'descending native integer V lemma count, then Unicode codepoint lemma order'},
            'entries': records, 'quarantine': quarantine, 'inspection': evidence}


def validate_inventory(inventory):
    keys = {'schemaVersion', 'source', 'entries', 'quarantine', 'inspection'}
    require(set(inventory) == keys and inventory['schemaVersion'] == 1, 'Inventory schema')
    require(inventory['source']['sha256'] == SOURCE_HASH, 'Unpinned source')
    entries = inventory['entries']
    require(len(entries) == 10291 and len(inventory['quarantine']) == 108, 'Full intended inventory required')
    require(len({x['id'] for x in entries}) == len(entries) == len({x['lemma'] for x in entries}), 'Duplicate identity')
    require(all(re.fullmatch(r'es:entry-\d{5,}', x['id']) and _inspector.INFINITIVE.fullmatch(x['lemma'])
                and type(x['count']) is int and x['count'] > 0 for x in entries), 'Invalid source entry')
    require(sum(x['count'] for x in entries) == 25063537, 'Candidate count sum')
    require(entries == sorted(entries, key=lambda x: (-x['count'], x['lemma'])), 'Source ordering')
    require(sum(x['lemma'].endswith('se') for x in entries) == 285, 'Pronominal inventory')
