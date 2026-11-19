"""Blind review receipts, retained failures, targeted invalidation and scoped exceptions."""
from .common import fingerprint, require, keys, strings
from .inventory import requirements_hash
from .validation import bindings, validate_candidate

CHECKERS = {'openai': {'model': 'gpt-6.1-sol', 'effort': 'medium', 'endpoint': 'codex-cli://chatgpt'},
            'umans': {'model': 'umans-deepseek-v4.1-flash-1017', 'effort': 'high',
                      'endpoint': 'https://api.code.umans.ai/v1/chat/completions'}}
DIMENSIONS = ['forms', 'completeness', 'meaning']


def validate_receipt(receipt, run):
    keys(receipt, ['runId', 'target', 'fingerprint', 'verdicts', 'reason'])
    require(receipt['runId'] == run['id'], 'Receipt run mismatch')
    require(isinstance(receipt['fingerprint'], str) and len(receipt['fingerprint']) == 64, 'Invalid fingerprint')
    dimensions = ['eligibility'] if '-cell-' not in receipt['target'] else DIMENSIONS
    require(set(receipt['verdicts']) == set(dimensions), 'Missing/unexpected review dimensions')
    require(all(v in ['pass', 'fail', 'uncertain'] for v in receipt['verdicts'].values()), 'Invalid verdict')
    require(isinstance(receipt['reason'], str), 'Invalid review reason')
    require(all(v == 'pass' for v in receipt['verdicts'].values()) or receipt['reason'].strip(), 'Failure/uncertainty requires reason')


def validate_run(run):
    keys(run, ['id', 'role', 'provider', 'model', 'effort', 'endpoint', 'requirementsHash',
               'promptHash', 'toolVersion', 'settings', 'requestHash', 'targets', 'usage', 'outputHash', 'attempt'])
    require(run['role'] in ['generate', 'review'], 'Invalid run role')
    require(run['requirementsHash'] == requirements_hash(), 'Requirements changed: fresh review required')
    from .jobs import GENERATION, REVIEW, LEGACY_REVIEW
    known_prompts = [GENERATION] if run['role'] == 'generate' else [REVIEW, LEGACY_REVIEW]
    require(run['promptHash'] in [fingerprint(p) for p in known_prompts], 'Unrecognized review prompt')
    expected = CHECKERS[run['provider']]
    require(all(run[k] == expected[k] for k in ['model', 'effort', 'endpoint']), 'Model/route/settings substitution')
    cap = 32768 if run['role'] == 'generate' else run['settings'].get('max_completion_tokens', 8192)
    require(run['provider'] == 'openai' or cap in [8192, 16384, 32768], 'Unknown review output cap')
    expected_settings = ({'reasoning_effort': expected['effort'], 'authentication': 'chatgpt'}
                         if run['provider'] == 'openai' else
                         {'reasoning_effort': expected['effort'], 'max_completion_tokens': cap, 'stream': False})
    require(run['settings'] == expected_settings, 'Unrecognized provider request settings')
    require(run['toolVersion'] == 'corpus-tools-1', 'Unknown tool version')
    strings(run['targets'])
    for key in ['id', 'promptHash', 'requestHash']:
        require(isinstance(run[key], str) and run[key].strip(), f'Missing run {key}')


def exception_for(issue, digest, exceptions):
    for exception in exceptions:
        keys(exception, ['id', 'approvedBy', 'rationale', 'targets', 'checks', 'standing', 'revoked'], ['fingerprints'])
        require(exception['approvedBy'] == 'Cormac Bracken' and isinstance(exception['rationale'], str)
                and exception['rationale'].strip(), 'Only a reasoned maintainer exception is valid')
        strings(exception['targets']); strings(exception['checks'])
        require(type(exception['standing']) is bool and type(exception['revoked']) is bool, 'Exception flags')
        if exception['revoked']:
            continue
        if issue['target'] not in exception['targets'] and '*' not in exception['targets']:
            continue
        if issue['check'] not in exception['checks']:
            continue
        if not exception['standing'] and exception.get('fingerprints', {}).get(issue['target']) != digest:
            continue
        return exception['id']
    return None


def review_index(ledger):
    runs = {r['id']: r for r in ledger['runs']}
    require(len(runs) == len(ledger['runs']), 'Duplicate run ID')
    for run in runs.values():
        validate_run(run)
    receipts = {}
    for receipt in ledger['receipts']:
        require(receipt['runId'] in runs, 'Unknown review run')
        run = runs[receipt['runId']]
        require(run['role'] == 'review', 'Generation never counts as checking')
        validate_receipt(receipt, run)
        require(receipt['target'] in run['targets'], 'Receipt outside requested scope')
        key = (receipt['runId'], receipt['target'])
        require(key not in receipts, 'Duplicate review receipt')
        receipts[key] = receipt
    invalid = set()
    for item in ledger['invalidations']:
        keys(item, ['runId', 'target', 'reason'])
        require(isinstance(item['reason'], str) and item['reason'].strip(), 'Invalidation requires reason')
        require((item['runId'], item['target']) in receipts, 'Unknown invalidated receipt')
        invalid.add((item['runId'], item['target']))
    indexed = {}
    for (run_id, target), receipt in receipts.items():
        if (run_id, target) not in invalid:
            indexed.setdefault((target, runs[run_id]['provider'], receipt['fingerprint']), []).append(receipt)
    return indexed


def acceptance(entry, candidate, ledger, index=None):
    failures = validate_candidate(entry, candidate)
    current = bindings(entry, candidate)
    indexed = review_index(ledger) if index is None else index
    evidence = {}
    for target, digest in current.items():
        evidence[target] = {}
        for provider in CHECKERS:
            relevant = indexed.get((target, provider, digest), [])
            # An unchanged failed judgment cannot be erased by a later lucky pass.
            bad = [r for r in relevant if any(v != 'pass' for v in r['verdicts'].values())]
            if bad or not relevant:
                failures.append({'target': target, 'check': f'review:{provider}',
                                 'reason': '; '.join(r['reason'] for r in bad) if bad else 'Missing/current review not approved'})
            evidence[target][provider] = [r['runId'] for r in relevant]
    for failure in failures:
        failure['exceptionId'] = exception_for(failure, current.get(failure['target']), ledger['exceptions'])
    return {'accepted': all(f['exceptionId'] for f in failures), 'failures': failures, 'evidence': evidence,
            'fingerprints': current, 'mode': 'exception' if failures else 'two-model'}


def empty_ledger():
    return {'schemaVersion': 1, 'runs': [], 'receipts': [], 'invalidations': [], 'exceptions': [], 'omissions': []}
