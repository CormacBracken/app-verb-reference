"""Opt-in offline import of explicitly saved source-gap assignments.

Run ``python -m tooling.production.unmatched`` from app/. This imports only
assignments present in unmatched-assignments.json, preserving unrelated lexical
records. It never guesses a paradigm, reads archives, or writes review evidence.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from tooling.corpus.common import read, require


def generate_records(root: Path, assignments_path: Path | None = None) -> list[dict]:
    inputs = root / 'corpus/production'
    saved = read(assignments_path if assignments_path is not None else inputs / 'unmatched-assignments.json')
    inventory = {entry['id']: entry for entry in read(root / 'corpus/inventory.json')['entries']}
    matches = {entry['id']: entry for entry in read(inputs / 'matches.json')['entries']}
    require(saved['schemaVersion'] == 1 and isinstance(saved['assignments'], list),
            'Expected explicit saved source-gap assignments')
    records, seen = [], set()
    for assignment in saved['assignments']:
        identity = assignment['entryId']
        require(identity not in seen, 'Duplicate saved source-gap assignment')
        seen.add(identity)
        entry = inventory[identity]
        require(assignment['headword'] == entry['lemma'] and assignment['frequency'] == entry['count'],
                'Saved assignment differs from measured inventory identity')
        require(matches[identity]['status'] == 'source-gap', 'Expected an original source gap')
        record = assignment['lexicalRecord']
        require(record['entry_id'] == identity and record['lemma'] == entry['lemma'],
                'Compact record differs from saved assignment identity')
        provenance = record.get('provenance', {})
        kind = provenance.get('kind')
        require(kind in ('inferred', 'source_attested') and provenance.get('assignment') and
                provenance.get('evidence'), 'Missing explicit source-gap assignment and evidence')
        require(assignment['assignmentStatus'] == kind.replace('_', '-'),
                'Saved assignment status differs from compact provenance')
        require(assignment.get('diagnostics'), 'Missing source-gap diagnostic forms')
        records.append(record)
    return records


def build_inputs(root: Path, destination: Path | None = None) -> list[dict]:
    path = root / 'corpus/production/lexicon.json'
    lexicon = read(path)
    records = generate_records(root)
    additions = {record['entry_id']: record for record in records}
    merged = [additions.pop(record['entry_id'], record) for record in lexicon['records']]
    merged.extend(additions.values())
    target = destination or path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({**lexicon, 'records': merged}, ensure_ascii=False, indent=2) + '\n')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--destination', type=Path, help='Write the merged lexicon to this path instead')
    args = parser.parse_args()
    print({'generated': [record['lemma'] for record in build_inputs(args.root, args.destination)]})
