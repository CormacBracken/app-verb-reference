"""Revisit conservative dictionary exclusions after routine execution ends.

Generation is not approval. Every resulting record remains review-required
until an independent Terra decision is saved. Assigned Sol and adapter cases
are outside this queue; all identities remain in the cohort denominator.
"""
import json
import time
from pathlib import Path

from tooling.production import enrichment as paid, enrichment_import as importer, compact_review
from tooling.production.runner import atomic_write, expand_production_entry, input_units
from tooling.corpus.common import canonical, read

DEST = paid.DEST
UPSTREAM = Path('/tmp/app-5u1-continue-v3-cache-20261121/job-status.json')


def event(kind, **details):
    row = {'kind':kind, **details}
    atomic_write(DEST/'pending-continuation-status.json', row)
    print(json.dumps(row, ensure_ascii=False), flush=True)


def main():
    while read(UPSTREAM)['state'] in ('starting','running'):
        event('waiting-for-routine-execution')
        time.sleep(60)
    if read(UPSTREAM)['state'] != 'succeeded' or read(DEST/'continuation-status.json')['kind'] != 'routine-execution-ended':
        event('upstream-not-complete'); return
    queue = read(DEST/'pending-routine-selection.json')['entries']
    evidence = paid.dictionary_evidence([entry['lemma'] for entry in queue])
    missing = [entry for entry in queue if entry['lemma'] not in evidence['entries']]
    atomic_write(DEST/'pending-routine-missing-dictionary.json', {'entries': missing})
    queue = [entry for entry in queue if entry['lemma'] in evidence['entries']]
    inputs = DEST.parent
    rules, templates = [read(inputs/(name+'.json')) for name in ('rules','templates')]
    requirements = read(paid.ROOT/'corpus/requirements.json')
    def save_packet(name):
        _, evidence, _ = paid.saved_batch(name)
        records = read(DEST/(name+'-records.json'))['records']
        material = []
        for record in records:
            result = expand_production_entry(record,requirements,rules,templates)
            material.append(compact_review.review_material(record,evidence,result,
                input_units(record,rules,templates,requirements),requirements,version=3,rules=rules))
        atomic_write(DEST/(name+'-terra-input.json'),{'entries':material})

    for number in range(1,100):
        name = f'pending-routine-{number:03}'
        if (DEST/(name+'.reserved')).exists():
            if (DEST/(name+'-decisions.json')).exists():
                if not (DEST/(name+'-terra-input.json')).exists():
                    if not (DEST/(name+'-records.json')).exists():
                        importer.integrate(name)
                    save_packet(name)
            else:
                call = next((c for c in read(DEST/'paid-usage.json')['calls'] if c['name']==name),None)
                if not call or call['status'] != 'response saved':
                    event('uncertain-call-stop',name=name); return
                event('incomplete-response-held',name=name)
            continue
        attempted = set()
        for call in read(DEST/'paid-usage.json')['calls']:
            job = read(DEST/(call['name']+'-job.json'))
            if job.get('purpose') != 'independent-compact-review':
                attempted.update(x['entry_id'] for x in json.loads(job['body']['messages'][1]['content']))
        current = {x['entry_id'] for x in read(inputs/'lexicon.json')['records']}
        selected = [x for x in queue if x['id'] not in attempted|current][:10]
        if not selected:
            event('pending-routine-scope-exhausted'); return
        job = (read(DEST/(name+'-job.json')) if (DEST/(name+'-job.json')).exists()
               else paid.prepare([x['lemma'] for x in selected], name))
        payload = json.loads(job['body']['messages'][1]['content'])
        if [(x['entry_id'],x['lemma']) for x in payload] != [(x['id'],x['lemma']) for x in selected]:
            event('stale-prepared-job-held',name=name); return
        prompt = paid.PROMPT + ' The supplied Spanish tables are nonreflexive. Select a common directly attested nonreflexive learner sense, or leave unresolved when only a pronominal/restricted use is supported. Preserve source labels and grammatical uncertainty.'
        if job['body']['messages'][0]['content'] not in (paid.PROMPT,prompt):
            event('unexpected-prepared-prompt-held',name=name); return
        job['body']['messages'][0]['content'] = prompt
        bound = len(canonical(job['body']))+4096
        job.update(inputTokenBound=bound,maxCostUSD=(bound*.15+8192*.60)/1e6)
        atomic_write(DEST/(name+'-job.json'),job)
        try:
            paid.dispatch(name)
        except ValueError as error:
            event('paid-call-held',name=name,error=str(error))
            return
        importer.integrate(name)
        save_packet(name)
        event('generation-saved-independent-review-required',name=name)


if __name__ == '__main__':
    main()
