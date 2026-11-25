"""Offline replacement benchmark. No provider, legacy review or release imports."""
from collections import Counter
from pathlib import Path

from tooling.corpus.common import fingerprint, read, require, write

CHECKERS = {
    'openai': ('gpt-6.1-sol', 'low'),
    'umans': ('umans-deepseek-v4.1-flash-1017', 'high'),
}


def mechanical(entry, candidate, uses, *, complete=True, require_gloss=True):
    """Check the saved offline contract against the independent required inventory."""
    errors = []
    if not isinstance(candidate, dict):
        return ['Missing candidate']
    try:
        require(set(candidate) == {'detail', 'contents'}, 'Candidate envelope')
        detail = candidate['detail']
        require(set(detail) == {'schemaVersion', 'entryId', 'cells'}, 'Detail fields')
        require(detail['schemaVersion'] == 1 and detail['entryId'] == entry['id'], 'Detail identity')
        cells = detail['cells']
        by_use = {cell['useId']: cell for cell in cells}
        expected_uses = {use['useId']: use for use in uses}
        require(len(by_use) == len(cells), 'Duplicate required cells')
        require(set(by_use) <= set(expected_uses), 'Unexpected uses')
        if complete:
            require(len(by_use) == len(uses), 'Missing required cells')
        packs = candidate['contents']
        require(len(packs) == 1 and packs[0]['userLanguage'] == 'en', 'English language pack')
        pack = packs[0]
        require(set(pack) == {'schemaVersion', 'entryId', 'userLanguage', 'cells'}, 'Pack fields')
        require(pack['schemaVersion'] == 1 and pack['entryId'] == entry['id'], 'Pack identity')
        require(set(pack['cells']) == {cell['id'] for cell in cells}, 'Gloss coverage')
        for cell in cells:
            use = expected_uses[cell['useId']]
            expected_id = entry['id'] + '-cell-' + use['useId'].split('-')[-1]
            require(cell['id'] == expected_id, 'Cell identity')
            require({k: v for k, v in cell.items() if k not in ('id', 'realization')} == use,
                    'Grammatical reference mismatch')
            realization = cell['realization']
            meaning = pack['cells'][cell['id']]
            require(isinstance(meaning.get('glosses'), list), 'Gloss array')
            if realization['kind'] == 'forms':
                require(set(realization) == {'kind', 'alternatives'}, 'Form fields')
                alternatives = realization['alternatives']
                require(isinstance(alternatives, list) and alternatives and
                        all(isinstance(x, str) and x.strip() for x in alternatives) and
                        len(set(alternatives)) == len(alternatives), 'Invalid alternatives')
                require(set(meaning) == {'glosses'} and isinstance(meaning['glosses'], list) and
                        all(isinstance(x, str) and x.strip() for x in meaning['glosses']), 'Invalid gloss')
                if require_gloss:
                    require(bool(meaning['glosses']), 'Missing gloss')
            else:
                require(realization == {'kind': 'absence'}, 'Unknown realization')
                require(set(meaning) == {'glosses', 'absenceExplanation'} and
                        isinstance(meaning['absenceExplanation'], str) and meaning['absenceExplanation'].strip(),
                        'Unexplained absence')
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        errors.append(str(error))
    return errors


def shared_inputs(rules, templates, requirements):
    return {'shared:rules': rules, 'shared:templates': templates,
            'shared:requirements': requirements,
            'shared:expander': Path(__file__).with_name('expand.py').read_text()}


def input_units(record, rules, templates, requirements):
    shared = shared_inputs(rules, templates, requirements)
    hashes = {unit: fingerprint(value) for unit, value in shared.items()}
    return {**hashes, 'lexical:' + record['entry_id']:
            fingerprint({'record': record, 'contextHashes': hashes})}


def load_reviews(inputs):
    """Verify retained job/response artifacts before trusting a receipt claim."""
    from .review import ingest
    path = Path(inputs) / 'reviews.json'
    claims = read(path) if path.exists() else []
    require(isinstance(claims, list), 'Expected review receipt array')
    valid, invalid = [], []
    for claim in claims:
        try:
            require(isinstance(claim, dict), 'Expected review receipt')
            for field in ('jobHash', 'responseHash'):
                digest = claim.get(field)
                require(isinstance(digest, str) and len(digest) == 64 and
                        all(char in '0123456789abcdef' for char in digest), 'Missing evidence hash')
            job = read(Path(inputs) / 'review-evidence' / (claim['jobHash'] + '.job.json'))
            response = read(Path(inputs) / 'review-evidence' / (claim['responseHash'] + '.response.json'))
            require(fingerprint(job) == claim['jobHash'] and fingerprint(response) == claim['responseHash'], 'Changed review evidence')
            require(claim in ingest(job, response), 'Receipt differs from retained response')
            valid.append(claim)
        except (ValueError, KeyError, TypeError, OSError) as error:
            invalid.append({'unit': claim.get('unit') if isinstance(claim, dict) else None, 'reason': str(error)})
    return valid, invalid


def review_status(units, receipts):
    """Both pinned checkers must cover each exact input version without disputes."""
    missing, stale, disputes = [], [], []
    for unit, digest in units.items():
        for provider, (model, effort) in CHECKERS.items():
            matches = [r for r in receipts if r.get('unit') == unit and r.get('provider') == provider]
            current = [r for r in matches if r.get('inputHash') == digest and
                       r.get('model') == model and r.get('effort') == effort and
                       all(isinstance(r.get(field), str) and len(r[field]) == 64 and
                           all(char in '0123456789abcdef' for char in r[field])
                           for field in ('jobHash', 'responseHash'))]
            stale.extend(r for r in matches if r.get('inputHash') != digest)
            if not current:
                missing.append({'unit': unit, 'provider': provider})
            elif any(r.get('verdict') != 'pass' for r in current):
                disputes.append({'unit': unit, 'provider': provider, 'receipts': current})
    return {'passed': not (missing or disputes), 'missing': missing, 'stale': stale, 'disputes': disputes}


def usage_summary(usage, accepted, receipts=()):
    categories = Counter()
    unknown = []
    seen = set()
    dollars = 0
    for attempt in usage:
        identity = attempt.get('id')
        require(isinstance(identity, str) and identity and identity not in seen, 'Duplicate/missing usage attempt ID')
        seen.add(identity)
        count = attempt.get('inputTokens'), attempt.get('outputTokens')
        if not all(type(n) is int and n >= 0 for n in count):
            unknown.append(identity)
        else:
            categories[attempt['category']] += sum(count)
        estimate = attempt.get('estimatedCostUSD')
        if isinstance(estimate, (int, float)) and estimate >= 0:
            dollars += estimate
    review_attempts = {(r['jobHash'], r['responseHash']) for r in receipts}
    accounted_attempts = {(a.get('jobHash'), a.get('responseHash')) for a in usage if a.get('category') in ('checking', 'rule-review', 'escalation', 'failure', 'retry') and all(type(a.get(k)) is int and a[k] >= 0 for k in ('inputTokens', 'outputTokens'))}
    unaccounted = [{'jobHash': job, 'responseHash': response} for job, response in sorted(review_attempts - accounted_attempts)]
    recurring = sum(categories[c] for c in ('enrichment', 'checking', 'escalation', 'failure', 'retry'))
    return {'tokensByCategory': dict(categories), 'allInKnownTokens': sum(categories.values()),
            'unknownUsageAttempts': unknown, 'unaccountedReviewAttempts': unaccounted, 'knownEstimatedCostUSD': dollars,
            'allInTokens': None if unknown or not usage else sum(categories.values()),
            'estimatedCostUSD': None if unknown or not usage or any(a.get('estimatedCostUSD') is None for a in usage) else dollars,
            'recurringTokens': recurring,
            'recurringTokensPerAccepted': recurring / accepted if accepted and not unknown and not unaccounted else None,
            'complete': not unknown and not unaccounted and bool(usage)}


def run(inputs, output, inventory_path, requirements_path):
    inputs, output = Path(inputs), Path(output)
    sample = read(inputs / 'sample.json')
    entries = sample['entries']
    require(len(entries) == 100 and len({e['id'] for e in entries}) == 100, 'Expected 100 distinct source entry IDs')
    inventory = read(inventory_path)
    from .sample import verify
    verify(sample, inventory)
    registry = {e['id']: e for e in inventory['entries']}
    for entry in entries:
        require(entry['id'] in registry and all(entry[k] == registry[entry['id']][k] for k in ('id', 'lemma', 'count')),
                'Sample differs from pinned inventory')
    requirements = read(requirements_path)
    uses = requirements['build']['requiredUses']
    require(len(uses) == 279, 'Expected 279 uses per entry')
    records = read(inputs / 'lexicon.json')
    if isinstance(records, dict):
        records = records['records']
    require(len({r['entry_id'] for r in records}) == len(records), 'Duplicate lexical records')
    require({r['entry_id'] for r in records} == {e['id'] for e in entries}, 'Lexicon must account for every sampled entry')
    lexicon = {r['entry_id']: r for r in records}
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    usage_path = inputs / 'usage.json'
    receipts, invalid_reviews = load_reviews(inputs)
    usage = read(usage_path) if usage_path.exists() else []
    from .expand import expand_entry
    rows, candidates = [], {}
    output.mkdir(parents=True, exist_ok=False)
    for entry in entries:
        record = lexicon[entry['id']]
        require(record['lemma'] == entry['lemma'], 'Lexical identity differs from sample')
        units = input_units(record, rules, templates, requirements)
        result = expand_entry(record, requirements, rules, templates)
        candidate = result['candidate']
        errors = mechanical(entry, candidate, uses)
        if candidate is not None:
            candidates[entry['id']] = candidate
            write(output / 'entries' / (entry['id'].replace(':', '-') + '.json'), candidate)
        rows.append({'id': entry['id'], 'lemma': entry['lemma'], 'cohort': entry['cohort'],
                     'stratum': entry['stratum'], 'requiredCells': 279,
                     'renderedCells': len(candidate['detail']['cells']) if candidate else 0,
                     'candidateHash': fingerprint(candidate), 'inputs': units,
                     'dependencies': {**result['dependencies'], 'cells': {target: {k: v for k, v in trace.items() if k != 'inputHashes'} for target, trace in result['dependencies']['cells'].items()}}, 'unresolved': result['unresolved'],
                     'lexicalUnresolved': record.get('unresolved', []),
                     'mechanicalErrors': errors, 'linguisticReview': review_status(units, receipts),
                     'accepted': False, 'referenceStatus': 'not-scored'})
    report = {'schemaVersion': 1, 'sampleHash': fingerprint(sample), 'inventoryHash': fingerprint(inventory),
              'requirementsHash': fingerprint(requirements), 'expectedEntries': 100, 'expectedCells': 27900,
              'renderedCells': sum(r['renderedCells'] for r in rows), 'entries': rows,
              'acceptedEntries': 0, 'invalidReviewEvidence': invalid_reviews, 'usage': usage_summary(usage, 0, receipts),
              'recommendation': 'stop', 'scaleGatePassed': False,
              'reason': 'Independent frozen reference scoring and both input reviews are required.'}
    write(output / 'report.json', report)
    return report


def evaluate(inputs, output, key_path, requirements_path=None):
    """Score frozen outputs after generation; never expose key to input reviewers."""
    from .compare import read_key, score, fault_detection
    inputs, output = Path(inputs), Path(output)
    report = read(output / 'report.json')
    key = read_key(key_path)
    freeze = read(Path(key_path).with_name('freeze.json'))
    require(freeze['sampleSha256'] == report['sampleHash'], 'Reference sample mismatch')
    require({e['entryId'] for e in key['entries']} == {r['id'] for r in report['entries']}, 'Reference denominator mismatch')
    requirements = read(requirements_path or Path(__file__).resolve().parents[2] / 'corpus/requirements.json')
    require(fingerprint(requirements) == report['requirementsHash'], 'Rebuild required: requirements changed')
    records = read(inputs / 'lexicon.json')
    records = records['records'] if isinstance(records, dict) else records
    lexicon = {r['entry_id']: r for r in records}
    require(len(lexicon) == len(records) == 100, 'Rebuild required: lexical identities changed')
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    require(fingerprint(read(inputs / 'sample.json')) == report['sampleHash'], 'Rebuild required: sample changed')
    receipts, invalid_reviews = load_reviews(inputs)
    report['invalidReviewEvidence'] = invalid_reviews
    candidates = {}
    for row in report['entries']:
        require(row['id'] in lexicon and input_units(lexicon[row['id']], rules, templates, requirements) == row['inputs'], 'Rebuild required: inputs changed since expansion')
        row['linguisticReview'] = review_status(row['inputs'], receipts)
        path = output / 'entries' / (row['id'].replace(':', '-') + '.json')
        candidate = read(path) if path.exists() else None
        require(fingerprint(candidate) == row['candidateHash'], 'Output changed since expansion')
        row['mechanicalErrors'] = mechanical({'id': row['id']}, candidate, requirements['build']['requiredUses'])
        row['lexicalUnresolved'] = lexicon[row['id']].get('unresolved', [])
        if candidate is not None:
            candidates[row['id']] = candidate
    scores = score(candidates, key)
    seeds = fault_detection(candidates, key)
    incorrect_approvals, false_rejections = [], []
    for row in report['entries']:
        reference = scores['perEntry'][row['id']]
        row['referenceStatus'] = reference
        row['accepted'] = (not row['mechanicalErrors'] and not row['unresolved'] and
                           not row['lexicalUnresolved'] and row['linguisticReview']['passed'] and reference['accepted'])
        if row['linguisticReview']['passed'] and (reference['failed'] or reference['missing']):
            incorrect_approvals.append(row['id'])
        if reference['accepted'] and any(r.get('verdict') == 'fail' for dispute in row['linguisticReview']['disputes'] for r in dispute['receipts']):
            false_rejections.append(row['id'])
    accepted = sum(row['accepted'] for row in report['entries'])
    usage_path = inputs / 'usage.json'
    usage = usage_summary(read(usage_path) if usage_path.exists() else [], accepted, receipts)
    strata, cohorts = {}, {}
    for field, groups in [('stratum', strata), ('cohort', cohorts)]:
        for group in sorted({row[field] for row in report['entries']}):
            rows = [r for r in report['entries'] if r[field] == group]
            groups[group] = {'attempted': len(rows), 'accepted': sum(r['accepted'] for r in rows),
                             'renderedCells': sum(r['renderedCells'] for r in rows)}
    gate = (accepted > 0 and usage['complete'] and usage['recurringTokensPerAccepted'] <= 2000 and
            seeds['allDetected'] and all(not r['unresolved'] and not r['lexicalUnresolved'] and
                                        not r['mechanicalErrors'] and r['linguisticReview']['passed'] for r in report['entries']) and
            scores['totals']['unresolvedEntries'] == 0 and scores['totals']['failed'] == 0 and scores['totals']['missing'] == 0)
    report.update(acceptedEntries=accepted, acceptedFraction=accepted / 100,
                  referenceScores=scores, seededFaults=seeds, byStratum=strata, byCohort=cohorts,
                  incorrectApprovals=incorrect_approvals, falseRejections=false_rejections,
                  usage=usage, scaleGatePassed=gate, recommendation='scale' if gate else 'stop',
                  reason='Scale requires complete coverage, resolved references, both reviews, all critical seeds detected, and measured recurring cost.')
    write(output / 'report.json', report)
    return report
