"""Compact input review jobs, deliberately independent of legacy cell jobs."""
from pathlib import Path
from tooling.corpus.common import canonical, fingerprint, read, require, write
from .runner import CHECKERS, shared_inputs

PROMPT = '''Independently check compact Spanish corpus inputs and English gloss inputs.
Evaluate linguistic correctness, alternatives, Rioplatense vos and European vosotros,
rare tenses, impersonal weather versus figurative personal uses, clitics and accents.
Assess each named unit and all fields; unverified/unresolved fields cannot pass.
Return JSON {"rows":[{"unit":"...","inputHash":"...","verdict":"pass|fail|unresolved","reason":"..."}]}.
Return exactly one row per unit. No tools, generator feedback, other judgments or answer key.
Shared rules are reviewed once, lexical assignments separately with the shared context.
'''


def prepare(inputs, output, requirements_path):
    inputs, output = Path(inputs), Path(output)
    records = read(inputs / 'lexicon.json')
    if isinstance(records, dict):
        records = records['records']
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    requirements = read(requirements_path)
    shared = shared_inputs(rules, templates, requirements)
    batches = [[{'unit': unit, 'value': value} for unit, value in shared.items()]]
    context_hashes = {unit: fingerprint(value) for unit, value in shared.items()}
    for offset in range(0, len(records), 10):
        batches.append([{'unit': 'lexical:' + record['entry_id'],
                         'value': {'record': record, 'contextHashes': context_hashes}}
                        for record in records[offset:offset + 10]])
    jobs = []
    output.mkdir(parents=True, exist_ok=False)
    for provider, (model, effort) in CHECKERS.items():
        for index, units in enumerate(batches):
            units = [{**unit, 'inputHash': fingerprint(unit['value'])} for unit in units]
            context = {} if index == 0 else {'requirements': requirements, 'rules': rules, 'templates': templates}
            body = {'model': model, 'reasoning_effort': effort,
                    'messages': [{'role': 'system', 'content': PROMPT},
                                 {'role': 'user', 'content': canonical({'units': units, 'context': context}).decode()}]}
            if provider == 'umans':
                body['max_tokens'] = 32768
            input_bound = len(canonical(body)) + 4096
            job = {'schemaVersion': 1, 'provider': provider, 'model': model, 'effort': effort,
                   'body': body, 'units': [{k: u[k] for k in ('unit', 'inputHash')} for u in units],
                   'estimatedInputTokenBound': input_bound if provider == 'umans' else None,
                   'maxCostUSD': round((input_bound * .15 + 32768 * .60) / 1e6, 8) if provider == 'umans' else 0}
            digest = fingerprint(job)
            filename = f'{provider}-{index:02}.json'
            write(output / filename, job)
            jobs.append({'path': filename, 'sha256': digest, 'maxCostUSD': job['maxCostUSD']})
    plan = {'schemaVersion': 1, 'jobs': jobs, 'maxCostUSD': round(sum(j['maxCostUSD'] for j in jobs), 8),
            'priceSource': 'https://app.umans.ai/models/umans-deepseek-v4.1-flash', 'priceChecked': '2026-11-19',
            'priceBasis': 'Uncached USD per million: input 0.15, output 0.60; UTF-8-byte bound + 4096 framing tokens.',
            'accountCaveat': 'GPT consumes existing account allowances/credits; no API dollar estimate.',
            'estimateLimit': 'Output caps are reservations, not expected usage. No retries or escalations included.'}
    write(output / 'plan.json', plan)
    return plan


def ingest(job, response):
    """Strict complete compact verdict ingestion. Failures never become passes."""
    require(job['provider'] in CHECKERS and (job['model'], job['effort']) == CHECKERS[job['provider']], 'Unpinned checker')
    require(job['body']['model'] == job['model'] and job['body']['reasoning_effort'] == job['effort'], 'Unpinned request')
    require(response.get('model') == job['model'], 'Checker model mismatch')
    rows = response['rows']
    require(isinstance(rows, list) and len(rows) == len(job['units']), 'Incomplete compact review')
    expected = {u['unit']: u['inputHash'] for u in job['units']}
    require({r['unit'] for r in rows} == set(expected) and len({r['unit'] for r in rows}) == len(rows), 'Duplicate/unexpected units')
    receipts = []
    for row in rows:
        require(set(row) == {'unit', 'inputHash', 'verdict', 'reason'}, 'Unexpected verdict fields')
        require(row['inputHash'] == expected[row['unit']], 'Stale input hash')
        require(row['verdict'] in ('pass', 'fail', 'unresolved') and isinstance(row['reason'], str), 'Invalid verdict')
        receipts.append({**row, 'provider': job['provider'], 'model': job['model'], 'effort': job['effort'],
                         'jobHash': fingerprint(job), 'responseHash': fingerprint(response)})
    return receipts
