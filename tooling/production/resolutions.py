"""Explicit construction corrections and evidence-bound, per-entry membership."""
import argparse
import re

from tooling.corpus.common import fingerprint, read, require, strings
from tooling.production.evidence import EvidenceStore


def decision_hash(decision):
    return fingerprint({k:v for k,v in decision.items() if k not in ('artifact','reviewer')})


def validate(resolution):
    require(resolution['version'] == 1 and re.fullmatch(r'[a-z0-9-]+',resolution['id']), 'Invalid resolution contract')
    strings([resolution['construction']])
    require(resolution['correction'] and resolution['sourceEvidence'], 'Missing correction or evidence')
    require(resolution['cases']['positive'] and resolution['cases']['boundary'], 'Missing representative cases')
    require(isinstance(resolution['dependencies'],dict), 'Missing construction dependencies')
    members = resolution['members']
    require(members and len({m['entry_id'] for m in members}) == len(members), 'Missing/duplicate membership')
    for member in members:
        require(len(member['inputHash']) == 64, 'Unbound lexical membership')
        strings(member['originalDisputes'],empty=True)
        strings(member['evidence'])
        require(set(member['evidence']) <= {'source:'+str(i) for i in range(len(resolution['sourceEvidence']))},
                'Unresolvable membership evidence')
        require(member['membership']['kind'] in ('property','reviewed','unknown','boundary'), 'Unknown membership contract')
        if member['membership']['kind'] == 'property':
            strings(member['membership']['path'])
            require('equals' in member['membership'], 'Missing lexical property')
            path = member['membership']['path']
            require(path[0] in ('pronominal','impersonal','construction_dependencies'), 'Linguistic membership requires independent review')
            if resolution['construction'] in ('stative-progressive','required-object-complement'):
                require(path == ['construction_dependencies',resolution['construction']], 'Construction membership requires explicit lexical evidence or review')


def save_resolution(inputs, resolution, replace=False):
    from tooling.production.runner import atomic_write
    validate(resolution)
    path = inputs/'resolutions'/(resolution['id']+'.json')
    require(replace or not path.exists(), 'Resolution already exists')
    store = EvidenceStore(inputs/'evidence-store')
    # Previous versions remain reachable in the immutable history manifest.
    history = read(path).get('history',[]) if path.exists() else []
    if path.exists(): history.append(read(path)['definitionRef'])
    ref = store.put(resolution)
    saved = {'version':1,'resolutionHash':fingerprint(resolution),'definitionRef':ref,'history':history}
    atomic_write(path,saved)
    return saved


def definitions(inputs):
    store = EvidenceStore(inputs/'evidence-store')
    for path in sorted((inputs/'resolutions').glob('*.json')):
        saved = read(path)
        resolution = store.get(saved['definitionRef'])
        validate(resolution)
        require(saved['resolutionHash'] == fingerprint(resolution) and path.stem == resolution['id'], 'Changed resolution binding')
        for previous in saved['history']: store.get(previous)
        yield resolution, saved['resolutionHash']


def active_pass(decisions, unit, digest):
    current = [d for d in decisions if d['unit'] == unit and d['inputHash'] == digest]
    return bool(current) and all(d['verdict'] == 'pass' for d in current)


def apply(inputs, units, decisions):
    """Return holds and explicit resolutions; never manufacture a lexical pass."""
    holds, resolved, bindings = [], set(), {}
    records = None
    for resolution, digest in definitions(inputs):
        relevant = [m for m in resolution['members'] if 'lexical:'+m['entry_id'] in units]
        if not relevant: continue
        rule_ok = active_pass(decisions,'resolution:'+resolution['id'],digest)
        dependencies_ok = all(units.get(k) == v for k,v in resolution['dependencies'].items())
        for member in relevant:
            unit = 'lexical:'+member['entry_id']
            current = units[unit]
            membership = member['membership']
            if records is None:
                records = {r['entry_id']:r for r in read(inputs/'lexicon.json')['records']} if (inputs/'lexicon.json').exists() else {}
            member_ok = False
            if membership['kind'] == 'property':
                value = records.get(member['entry_id'])
                for key in membership['path']:
                    value = value.get(key) if isinstance(value,dict) else None
                member_ok = value is not None and value == membership['equals']
            elif membership['kind'] == 'reviewed':
                member_ok = active_pass(decisions,'membership:'+resolution['id']+':'+member['entry_id'],
                                        fingerprint({'resolutionHash':digest,'member':member}))
            # A reviewed boundary establishes nonmembership but cannot erase a dispute.
            elif membership['kind'] == 'boundary':
                if active_pass(decisions,'membership:'+resolution['id']+':'+member['entry_id'],
                               fingerprint({'resolutionHash':digest,'member':member})):
                    continue
            approval = any(d['unit'] == unit and d['inputHash'] == current and d['verdict'] == 'pass'
                           and d.get('sharedResolutions',{}).get(resolution['id']) == digest for d in decisions)
            originals = {decision_hash(d):d for d in decisions if d['unit'] == unit and d['verdict'] == 'dispute'}
            originals_ok = all(h in originals for h in member['originalDisputes'])
            if not (rule_ok and dependencies_ok and member_ok and approval and originals_ok and member['inputHash'] == current):
                holds.append({'unit':unit,'resolution':resolution['id'],'reason':'Current correction, membership and per-entry review required'})
                continue
            bindings[unit] = {**bindings.get(unit,{}),resolution['id']:digest}
            resolved.update(member['originalDisputes'])
    return holds, resolved, bindings


def groups(inputs):
    """Group only disputes bearing explicit recorded construction metadata."""
    from tooling.production.runner import review_records
    decisions, _ = review_records(inputs)
    grouped = {}
    for decision in decisions:
        if decision['verdict'] == 'dispute' and decision.get('construction'):
            grouped.setdefault(decision['construction'],[]).append({
                'unit':decision['unit'],'inputHash':decision['inputHash'],
                'originalDispute':decision_hash(decision),'evidence':decision['evidence']})
    return grouped


def main():
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['groups','save'])
    parser.add_argument('inputs',type=Path)
    parser.add_argument('--definition',type=Path)
    parser.add_argument('--replace',action='store_true')
    args = parser.parse_args()
    if args.action == 'groups': print(groups(args.inputs))
    else:
        require(args.definition, 'Definition required')
        print(save_resolution(args.inputs,read(args.definition),args.replace))


if __name__ == '__main__': main()
