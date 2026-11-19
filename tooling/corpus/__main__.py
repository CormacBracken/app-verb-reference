"""Local corpus workflow. Network is reachable only through the explicit send command."""
import argparse
from pathlib import Path
from .common import read, write, fingerprint, require
from .source import import_source, validate_inventory
from .inventory import build_definition, requirements
from .reviews import empty_ledger, acceptance, review_index
from .jobs import prepare, send, extract, run_metadata, receipts_from
from .release import package, verify
from .generation import assemble_fragments, extract_generation
from .validation import validate_candidate
from .inventory import cell_id


def candidates_at(directory):
    result = {}
    for path in sorted(Path(directory).glob('*.json')):
        candidate = read(path)
        identity = candidate['detail']['entryId']
        require(identity not in result, 'Duplicate candidate entry')
        result[identity] = candidate
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('import'); p.add_argument('source'); p.add_argument('out'); p.add_argument('--previous')
    p = sub.add_parser('init'); p.add_argument('out')
    p = sub.add_parser('prepare'); p.add_argument('inventory'); p.add_argument('out'); p.add_argument('--entry', action='append', required=True)
    p.add_argument('--review-output-tokens', type=int, choices=[8192, 16384, 32768], default=32768, help='Umans review output cap including reasoning'); p.add_argument('--feedback', help='JSON target-to-reasons mapping for correction generation only'); p.add_argument('--provider', choices=['umans', 'openai'], help='Generation provider; review always uses both pinned checkers'); p.add_argument('--attempt', default='initial', help='Explicit new attempt ID for authorized rechecks/retries'); p.add_argument('--candidates'); p.add_argument('--targets', help='JSON array of changed/affected cell IDs')
    p = sub.add_parser('send'); p.add_argument('job'); p.add_argument('approval'); p.add_argument('spool')
    p = sub.add_parser('ingest'); p.add_argument('job'); p.add_argument('response'); p.add_argument('ledger'); p.add_argument('out')
    p = sub.add_parser('assemble'); p.add_argument('inventory'); p.add_argument('fragments'); p.add_argument('out')
    p = sub.add_parser('validate'); p.add_argument('inventory'); p.add_argument('candidates'); p.add_argument('ledger'); p.add_argument('out')
    for name in ['package', 'verify']:
        p = sub.add_parser(name); p.add_argument('inventory'); p.add_argument('source'); p.add_argument('candidates'); p.add_argument('ledger'); p.add_argument('directory'); p.add_argument('--audit')
    args = parser.parse_args()
    if args.command == 'import':
        artifact = import_source(args.source, read(args.previous) if args.previous else None)
        validate_inventory(artifact); write(args.out, artifact)
        print(f"Imported {len(artifact['entries'])} candidates; quarantined {len(artifact['quarantine'])}; {fingerprint(artifact)}")
    elif args.command == 'init':
        require(not Path(args.out).exists(), 'Ledger already exists')
        write(args.out, empty_ledger())
    elif args.command == 'prepare':
        inventory = read(args.inventory); validate_inventory(inventory)
        entries = {e['id']: e for e in inventory['entries']}
        candidates = candidates_at(args.candidates) if args.candidates else {}
        require(not (args.candidates and args.provider and not args.feedback), 'Review always uses both checking providers')
        selected = read(args.targets) if args.targets else None
        feedback = read(args.feedback) if args.feedback else None
        require(feedback is None or (args.candidates and selected), 'Correction feedback requires a candidate and explicit targets')
        jobs = []
        for identity in args.entry:
            require(identity in entries, f'Unknown entry ID {identity}')
            candidate = candidates[identity] if args.candidates else None
            planned = prepare(entries[identity], 'generate' if feedback is not None or not args.candidates else 'review', candidate, selected, args.attempt, args.provider or 'umans', feedback, args.review_output_tokens)
            for job in planned:
                path = Path(args.out) / f'{job["id"]}-{fingerprint(job)[:12]}.json'
                require(not path.exists(), 'Prepared job exists')
                write(path, job)
                jobs.append({'path': str(path), 'sha256': fingerprint(job), 'maxCostUSD': job['maxCostUSD']})
        write(Path(args.out) / 'plan.json', {'jobs': jobs, 'maxCostUSD': round(sum(j['maxCostUSD'] for j in jobs), 8),
              'note': 'No requests sent. USD total reserves Umans API spending only; GPT uses existing account allowances/credits without a dollar/output cap. Approval required.'})
        print(f"Prepared {len(jobs)} jobs; maximum estimated Umans API USD {sum(j['maxCostUSD'] for j in jobs):.4f}; no calls sent")
    elif args.command == 'send':
        job = read(args.job); spool = Path(args.spool)
        response = send(job, read(args.approval), spool)
        # Keep only final text/status/usage, never model reasoning or credentials.
        if job['provider'] == 'umans':
            for choice in response.get('choices', []):
                choice.get('message', {}).pop('reasoning_content', None)
        else:
            response['output'] = [x for x in response.get('output', []) if x.get('type') == 'message']
        write(spool / f'{fingerprint(job)}.response.json', response)
    elif args.command == 'ingest':
        job, response, ledger = read(args.job), read(args.response), read(args.ledger)
        answer, operations = extract_generation(job, response) if job['role'] == 'generate' else (extract(job, response), [])
        run = run_metadata(job, response, answer)
        require(not any(r['id'] == run['id'] for r in ledger['runs']), 'Run already ingested')
        if job['role'] == 'review':
            ledger['receipts'] += receipts_from(job, answer, run)
        else:
            require(answer['detail']['entryId'] == job['targets'][0], 'Wrong generated identity')
            require(not Path(args.out).exists(), 'Candidate exists; preserve earlier content separately')
            full_count = len(build_definition()['requiredUses'])
            write(args.out, {'job': job, 'candidate': answer, 'normalizations': operations} if len(job['targets'])-1 < full_count else answer)
        ledger['runs'].append(run); write(args.ledger, ledger)
    elif args.command == 'assemble':
        inventory = read(args.inventory); validate_inventory(inventory)
        grouped = {}
        for path in sorted(Path(args.fragments).glob('*.json')):
            fragment = read(path)
            grouped.setdefault(fragment['job']['targets'][0], []).append(fragment)
        entries = {e['id']: e for e in inventory['entries']}
        require(set(grouped) <= set(entries), 'Unknown fragment entry')
        for identity, fragments in grouped.items():
            candidate = assemble_fragments(entries[identity], fragments)
            path = Path(args.out) / (identity.replace(':', '-') + '.json')
            require(not path.exists(), 'Candidate exists; preserve earlier version')
            write(path, candidate)
        print(f'Assembled {len(grouped)} complete candidates; no linguistic approval implied')
    elif args.command == 'validate':
        inventory = read(args.inventory); validate_inventory(inventory)
        entries = {e['id']: e for e in inventory['entries']}
        candidates, ledger = candidates_at(args.candidates), read(args.ledger)
        require(set(candidates) <= set(entries), 'Unknown candidate')
        index = review_index(ledger)
        reports = {i: acceptance(entries[i], c, ledger, index) for i, c in candidates.items()}
        write(args.out, reports)
        print(f"{sum(r['accepted'] for r in reports.values())}/{len(reports)} supplied entries accepted; intended {len(entries)}")
        if not all(r['accepted'] for r in reports.values()):
            raise SystemExit(1)
    else:
        inventory, ledger = read(args.inventory), read(args.ledger)
        require(import_source(args.source, inventory) == inventory, 'Inventory differs from pinned source import')
        candidates = candidates_at(args.candidates)
        if args.command == 'package':
            require(args.audit, '--audit outside runtime directory required')
            audit = Path(args.audit).resolve(); directory = Path(args.directory).resolve()
            require(not audit.is_relative_to(directory), 'Review report must stay outside runtime bundle')
            package(inventory, candidates, ledger, directory, audit)
        else:
            verify(inventory, candidates, ledger, args.directory)
        print('Saved-artifact release validation passed; no model calls')


if __name__ == '__main__':
    main()
