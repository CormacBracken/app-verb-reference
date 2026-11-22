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
    scope = resolution.get('scope')
    if scope is not None:
        require(isinstance(scope,dict) and set(scope) == {'cohortTicket','inventoryHash','cohortHash'},
                'Invalid resolution cohort scope')
        strings([scope['cohortTicket']])
        require(all(isinstance(scope[k],str) and re.fullmatch(r'[0-9a-f]{64}',scope[k])
                    for k in ('inventoryHash','cohortHash')), 'Invalid resolution cohort binding')
    require(resolution['correction'] and resolution['sourceEvidence'], 'Missing correction or evidence')
    for evidence in resolution['sourceEvidence']:
        require(all(k in evidence for k in ('sourceRef','sourceHash','archiveHash','lemma','senseIds')), 'Unbound shared source evidence')
        strings(evidence['senseIds'],empty=True)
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
    from tooling.production import enrichment as paid
    resolution = {**resolution,'sourceEvidence':[dict(e) for e in resolution['sourceEvidence']]}
    store = EvidenceStore(inputs/'evidence-store')
    for evidence in resolution['sourceEvidence']:
        if 'snapshot' in evidence:
            snapshot = evidence.pop('snapshot')
            paid.verify_dictionary_evidence(snapshot)
            evidence.update(sourceRef=store.put(snapshot),sourceHash=fingerprint(snapshot),
                            archiveHash=snapshot['archive']['sha256'])
    validate(resolution)
    scoped_cohort(inputs,resolution)
    for evidence in resolution['sourceEvidence']:
        paid.verify_dictionary_evidence(store.get(evidence['sourceRef']))
    source_snapshots(inputs,resolution)
    path = inputs/'resolutions'/(resolution['id']+'.json')
    require(replace or not path.exists(), 'Resolution already exists')
    # Previous versions remain reachable in the immutable history manifest.
    history = read(path).get('history',[]) if path.exists() else []
    if path.exists():
        previous = store.get(read(path)['definitionRef'])
        require({m['entry_id'] for m in previous['members']} <= {m['entry_id'] for m in resolution['members']}, 'Retain former members as explicit reviewed boundaries')
        require(previous.get('scope') is None or previous['scope'] == resolution.get('scope'),
                'Cannot remove or change an existing cohort scope')
        history.append(read(path)['definitionRef'])
    ref = store.put(resolution)
    saved = {'version':1,'resolutionHash':fingerprint(resolution),'definitionRef':ref,'history':history}
    atomic_write(path,saved)
    index_path = inputs/'resolutions/index.json'
    index = read(index_path) if index_path.exists() else {}
    index[resolution['id']] = saved
    atomic_write(index_path,index)
    return saved


def source_snapshots(inputs, resolution):
    store = EvidenceStore(inputs/'evidence-store')
    archive = next(s['archive'] for s in read(inputs/'sources.json')['sources'] if s['id']=='kaikki-Spanish-local')
    snapshots = {}
    for evidence in resolution['sourceEvidence']:
        snapshot = store.get(evidence['sourceRef'])
        require(fingerprint(snapshot) == evidence['sourceHash'] and snapshot['archive'] == archive
                and evidence['archiveHash'] == archive['sha256'], 'Changed resolution source binding')
        entries = snapshot['entries'].get(evidence['lemma'],[])
        require(entries and all(e['sourceEntry'].get('word') == evidence['lemma'] and
                               e['sourceEntry'].get('pos') == 'verb' for e in entries), 'Missing resolution source facts')
        available = {s.get('id') for e in entries for s in e['sourceEntry'].get('senses',[])}
        require(set(evidence['senseIds']) <= available, 'Missing selected resolution sense')
        snapshots[evidence['sourceHash']] = snapshot
    return snapshots


def scoped_cohort(inputs, resolution, inventory=None):
    """Bind an optional hold scope to the saved, immutable cohort membership."""
    scope = resolution.get('scope')
    if scope is None:
        return None
    if inventory is None:
        from tooling.production.runner import ROOT
        inventory = read(ROOT/'corpus/inventory.json')
    require(fingerprint(inventory) == scope['inventoryHash'], 'Changed resolution inventory binding')
    manifest = read(inputs/'cohorts.json')
    require(manifest['inventoryHash'] == scope['inventoryHash'], 'Changed resolution inventory binding')
    cohorts = [c for c in manifest['cohorts'] if c['ticket'] == scope['cohortTicket']]
    require(len(cohorts) == 1 and fingerprint(cohorts[0]) == scope['cohortHash'],
            'Changed resolution cohort binding')
    cohort = cohorts[0]
    identities = [entry['id'] for entry in cohort['members']]
    require(len(identities) == cohort['count'] and len(set(identities)) == len(identities),
            'Invalid resolution cohort identities')
    first, last = cohort['firstPosition'], cohort['lastPosition']
    require(isinstance(first,int) and not isinstance(first,bool) and isinstance(last,int) and not isinstance(last,bool)
            and 1 <= first <= last <= len(inventory['entries']), 'Invalid resolution cohort positions')
    expected = [{'position':position, 'id':entry['id'], 'lemma':entry['lemma']}
                for position,entry in enumerate(inventory['entries'][first-1:last],first)]
    require(cohort['members'] == expected, 'Resolution cohort does not match inventory order')
    return set(identities)


def definitions(inputs, inventory=None):
    store = EvidenceStore(inputs/'evidence-store')
    paths = {p.stem:p for p in (inputs/'resolutions').glob('*.json') if p.stem != 'index'}
    index_path = inputs/'resolutions/index.json'
    if not paths and not index_path.exists(): return
    index = read(index_path)
    require(set(paths) == set(index), 'Missing resolution manifest')
    for identity, saved in sorted(index.items()):
        require(read(paths[identity]) == saved, 'Changed resolution registry binding')
        resolution = store.get(saved['definitionRef'])
        validate(resolution)
        scoped_cohort(inputs,resolution,inventory)
        source_snapshots(inputs,resolution)
        require(saved['resolutionHash'] == fingerprint(resolution) and identity == resolution['id'], 'Changed resolution binding')
        for previous in saved['history']:
            historical = store.get(previous)
            require({m['entry_id'] for m in historical['members']} <= {m['entry_id'] for m in resolution['members']}, 'Lost historical membership')
            require(historical.get('scope') is None or historical['scope'] == resolution.get('scope'),
                    'Cannot remove or change an existing cohort scope')
            source_snapshots(inputs,historical)
        yield resolution, saved['resolutionHash']


def active_pass(decisions, unit, digest):
    current = [d for d in decisions if d['unit'] == unit and d['inputHash'] == digest]
    return bool(current) and all(d['verdict'] == 'pass' for d in current)


def resolution_snapshot(inputs, inventory=None):
    """Load and validate immutable resolution material once for a batch."""
    return [(resolution,digest,scoped_cohort(inputs,resolution,inventory))
            for resolution,digest in definitions(inputs,inventory)]


def apply(inputs, units, decisions, inventory=None, snapshot=None):
    """Return holds and explicit resolutions; never manufacture a lexical pass."""
    holds, resolved, bindings = [], set(), {}
    records = None
    snapshot = resolution_snapshot(inputs,inventory) if snapshot is None else snapshot
    current_definitions = {r['id']:(r,h) for r,h,_ in snapshot}
    for decision in decisions:
        if decision['unit'] not in units: continue
        for identity, digest in decision.get('sharedResolutions',{}).items():
            current = current_definitions.get(identity)
            if current is None or not any('lexical:'+m['entry_id'] == decision['unit'] for m in current[0]['members']):
                holds.append({'unit':decision['unit'],'resolution':identity,'reason':'Missing retained resolution membership'})
    for resolution, digest, scope in snapshot:
        if scope is not None:
            represented = {m['entry_id'] for m in resolution['members']}
            unrepresented = scope - represented
            for unit in units:
                if unit.startswith('lexical:') and unit.removeprefix('lexical:') in unrepresented:
                    holds.append({'unit':unit,'resolution':resolution['id'],
                                  'reason':'Scoped entry requires explicit reviewed membership or boundary'})
        relevant = [m for m in resolution['members'] if 'lexical:'+m['entry_id'] in units]
        if not relevant: continue
        rule_ok = active_pass(decisions,'resolution:'+resolution['id'],digest)
        dependencies_ok = all(units.get(k) == v for k,v in resolution['dependencies'].items())
        for member in relevant:
            unit = 'lexical:'+member['entry_id']
            current = units[unit]
            membership = member['membership']
            member_ok = False
            if membership['kind'] == 'property':
                if records is None:
                    records = {r['entry_id']:r for r in read(inputs/'lexicon.json')['records']} if (inputs/'lexicon.json').exists() else {}
                value = records.get(member['entry_id'])
                for key in membership['path']:
                    value = value.get(key) if isinstance(value,dict) else None
                member_ok = value is not None and value == membership['equals']
            elif membership['kind'] == 'reviewed':
                member_ok = active_pass(decisions,'membership:'+resolution['id']+':'+member['entry_id'],
                                        fingerprint({'resolutionHash':digest,'member':member}))
            # A reviewed boundary establishes nonmembership but cannot erase a dispute.
            elif membership['kind'] == 'boundary':
                if member['inputHash'] == current and active_pass(decisions,'membership:'+resolution['id']+':'+member['entry_id'],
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
