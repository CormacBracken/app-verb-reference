"""Independent frozen-reference comparator; imports no generation code.

Run: python3 -m tooling.benchmark.compare --candidates DIR --key KEY --output FILE
The evaluator must be isolated from generation and blind review workers.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import unicodedata


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def normalized(value):
    return unicodedata.normalize('NFC', value).strip()


def read_key(path):
    path = Path(path)
    key = json.loads(path.read_text())
    manifest = json.loads(path.with_name('freeze.json').read_text())
    if digest(key) != manifest['keySha256']:
        raise ValueError('Frozen independent reference hash mismatch')
    sources = json.loads(path.with_name('sources.json').read_text())
    if digest(sources) != manifest['sourcesSha256']:
        raise ValueError('Frozen source evidence hash mismatch')
    if not key.get('frozen'):
        raise ValueError('Reference key is not frozen')
    return key


def _cells(candidate):
    return {cell['useId']: cell for cell in candidate.get('detail', {}).get('cells', [])}


def _meaning(candidate, cell):
    packs = [pack for pack in candidate.get('contents', []) if pack.get('userLanguage') == 'en']
    if len(packs) != 1:
        return {}
    return packs[0].get('cells', {}).get(cell['id'], {})


def score(candidates, key):
    """Return per-entry counts; unresolved reference coverage never becomes approval.

    A case is one curated assertion, not one required grammatical cell. Mechanical
    coverage remains the runner's separate 279-cell gate. Error details deliberately
    omit expected answers so orchestration logs do not disclose the hidden key.
    """
    if not key.get('frozen'):
        raise ValueError('Refusing to score an unfrozen key')
    result = {'keyHash': digest(key), 'frozen': True, 'perEntry': {}, 'totals': {}}
    for entry in key['entries']:
        candidate = candidates.get(entry['entryId'], {})
        cells = _cells(candidate)
        row = {name: 0 for name in ('passed', 'failed', 'missing')}
        row.update(unresolved=len(entry['unresolved']), errors=[], split=entry['split'],
                   cohort=entry['cohort'], stratum=entry['stratum'])
        for case in entry['cases']:
            cell = cells.get(case['useId'])
            failures = []
            if cell is None:
                row['missing'] += 1
                row['errors'].append({'caseId': case['id'], 'useId': case['useId'], 'gate': 'missing-reference-cell'})
                continue
            realization = cell.get('realization', {})
            if realization.get('kind') != case.get('kind', 'forms'):
                failures.append('realization-kind')
            if 'alternatives' in case:
                actual = realization.get('alternatives', [])
                if not isinstance(actual, list) or set(map(normalized, actual)) != set(map(normalized, case['alternatives'])):
                    failures.append('spanish-alternatives')
            meaning = _meaning(candidate, cell)
            glosses = meaning.get('glosses', [])
            text = ' | '.join(glosses) if isinstance(glosses, list) else ''
            for pattern in case.get('glossPatterns', []):
                if not re.search(pattern, text, re.I):
                    failures.append('gloss-meaning')
                    break
            for pattern in case.get('forbiddenGlossPatterns', []):
                if re.search(pattern, text, re.I):
                    failures.append('false-personal-use')
                    break
            if case.get('kind') == 'absence':
                explanation = meaning.get('absenceExplanation', '')
                if glosses or not explanation.strip():
                    failures.append('unexplained-absence')
                for pattern in case.get('explanationPatterns', []):
                    if not re.search(pattern, explanation, re.I):
                        failures.append('absence-meaning')
                        break
            if failures:
                row['failed'] += 1
                row['errors'].append({'caseId': case['id'], 'useId': case['useId'], 'gate': sorted(set(failures))})
            else:
                row['passed'] += 1
        row['referenceComplete'] = not entry['unresolved']
        row['accepted'] = bool(entry['cases']) and row['referenceComplete'] and not row['failed'] and not row['missing']
        result['perEntry'][entry['entryId']] = row
    result['totals'] = {field: sum(row[field] for row in result['perEntry'].values())
                        for field in ('passed', 'failed', 'missing', 'unresolved', 'accepted')}
    result['totals']['attempted'] = len(key['entries'])
    result['totals']['heldoutEntries'] = sum(row['split'] == 'heldout' for row in result['perEntry'].values())
    result['totals']['unresolvedEntries'] = sum(bool(row['unresolved']) for row in result['perEntry'].values())
    return result


FAULTS = ('incorrect-participle', 'missing-vos-form', 'erroneous-shared-tense-rule',
          'mistranslated-gloss', 'false-personal-use')


def seed_fault(candidates, name, key):
    """Mutate an isolated candidate copy through the public output seam.

    All matching targets are changed for the shared-rule fault. No saved source,
    reference artifact, decision or caller-owned candidate is modified.
    """
    if name not in FAULTS:
        raise ValueError(f'Unknown seeded fault: {name}')
    mutated = copy.deepcopy(candidates)
    targets = key['faultTargets'][name]
    changed = 0
    for target in targets:
        candidate = mutated.get(target['entryId'])
        if candidate is None:
            continue
        cell = _cells(candidate).get(target['useId'])
        if cell is None:
            continue
        if name == 'missing-vos-form':
            candidate['detail']['cells'].remove(cell)
        elif name in ('incorrect-participle', 'erroneous-shared-tense-rule'):
            cell['realization'] = {'kind': 'forms', 'alternatives': ['BENCHMARK_INVALID_FORM']}
        elif name == 'mistranslated-gloss':
            for pack in candidate['contents']:
                if pack['userLanguage'] == 'en':
                    pack['cells'][cell['id']] = {'glosses': ['I eat']}
        else:
            cell['realization'] = {'kind': 'forms', 'alternatives': ['llueves']}
            for pack in candidate['contents']:
                if pack['userLanguage'] == 'en':
                    pack['cells'][cell['id']] = {'glosses': ['you rain']}
        changed += 1
    if changed != len(targets):
        raise ValueError(f'Seed {name} could not reach all required targets ({changed}/{len(targets)})')
    return mutated


def fault_detection(candidates, key):
    """A seed counts only if a previously passing targeted case becomes a failure.

    Already failing/missing baselines are untestable, never claimed detected.
    """
    baseline = score(candidates, key)
    rows = []
    for name in FAULTS:
        targets = key['faultTargets'][name]
        existing = {(entry_id, error['useId']) for entry_id, row in baseline['perEntry'].items() for error in row['errors']}
        if any((t['entryId'], t['useId']) in existing for t in targets):
            rows.append({'fault': name, 'detected': False, 'status': 'baseline-target-not-passing'})
            continue
        try:
            after = score(seed_fault(candidates, name, key), key)
        except ValueError as error:
            rows.append({'fault': name, 'detected': False, 'status': str(error)})
            continue
        caught = [error for t in targets for error in after['perEntry'][t['entryId']]['errors'] if error['useId'] == t['useId']]
        rows.append({'fault': name, 'detected': len(caught) >= len(targets), 'status': 'executed', 'gates': [e['gate'] for e in caught]})
    return {'faults': rows, 'allDetected': all(row['detected'] for row in rows)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidates', required=True, type=Path)
    parser.add_argument('--key', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    key = read_key(args.key)
    candidates = {entry['entryId']: json.loads((args.candidates / (entry['entryId'].replace(':', '-') + '.json')).read_text())
                  for entry in key['entries'] if (args.candidates / (entry['entryId'].replace(':', '-') + '.json')).exists()}
    result = score(candidates, key)
    result['seededFaults'] = fault_detection(candidates, key)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(canonical(result))


if __name__ == '__main__':
    main()
