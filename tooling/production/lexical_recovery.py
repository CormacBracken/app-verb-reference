"""Resume source-only recovery of held routine lexical decisions.

Original generation/escalation artifacts are immutable history. Each new batch
has fresh generation and independent review messages; existing paid dispatcher
enforces lifetime budget, source verification and no automatic paid retries.
"""
import argparse
import json
import re
from collections import Counter

from tooling.corpus.common import canonical, fingerprint, read, require, write
from tooling.production import enrichment as paid, compact_review
from tooling.production.budget import remaining
from tooling.production.enrichment_import import integrate
from tooling.production.runner import atomic_write, preflight_review

PLAN = paid.DEST/'lexical-recovery-plan.json'
GENERATION_BATCH_SIZE = 4
HARD = re.compile(r'stativ|progressiv|impersonal|subjectless|valency mismatch|'
    r'no (?:independent|standalone|common directly attested|directly attested nonreflexive|reliable nonreflexive)|'
    r'only (?:an? |a regional )?alternative|alternative.form (?:gloss|entry)|'
    r'only.*(?:pronominal|reflexive|archaic)|meaning unresolved|'
    r'English fields are left blank|gloss.*(?:not supplied|not attested)|'
    r'common.*(?:pronominal|reflexive)|rare/ambiguous|homographic|dialect.*target', re.I)
POLICY = '''\nSelect one directly source-attested, nonpronominal, personal learner sense. Other unrelated senses need not be represented and their omission alone is not an unresolved defect. Preserve necessary register/topic/region restrictions of the selected sense, without inventing restrictions from other senses. If the source English gloss itself supplies the argument structure, inflect a natural English learner phrase with explicit open objects/complements; a missing Spanish transitivity tag alone does not prohibit an ordinary argument frame already entailed by that gloss. Do not assert a Spanish preposition not evidenced in the source. Do not convert an explicitly intransitive Spanish sense into a transitive one by ignoring its label. Keep genuine selected-sense ambiguity, missing definitions, pronominal-only usage, stative/progressive incompatibility, and personal/impersonal mismatch unresolved. Never choose an unrelated sense merely to bypass a defect. Omitted unselected senses and synonymous English alternatives are scope notes, not unresolved problems. Generation is not approval.'''


def routine_route(row, match, evidence):
    """Require an actual personal definition before interpreting scope notes."""
    if 'unresolved' not in row:
        return 'Source/import/adapter failure remains outside lexical recovery'
    if row['lemma'] in ('ser','estar','poder','haber'):
        return 'Sol-assigned hard case'
    if row['lemma'].endswith('se') or match['status']!='exact-match':
        return 'Pronominal or nonexact assignment requires targeted handling'
    definitions=[]
    for entry in evidence:
        for sense in entry['sourceEntry'].get('senses',[]):
            tags=set(sense.get('tags',[]))
            glosses=sense.get('glosses',[])
            if (sense.get('form_of') or sense.get('alt_of')
                    or tags & {'reflexive','pronominal','impersonal','obsolete','archaic'}):
                continue
            direct=[g for g in glosses if not re.search(
                r'^(?:synonym of|alternative (?:form|spelling) of|only used in|syntactic variant of|form of)\b',g,re.I)]
            definitions.extend(direct)
    if not definitions:
        return 'No direct current nonpronominal personal lexical definition in pinned evidence'
    # Unselected-sense limitations cannot turn a dynamic selected sense into a
    # stative defect. Keep all other positive uncertainty language conservative.
    notes=re.split(r';\s*|(?<=[.!?])\s+', '; '.join(row.get('unresolved',[])))
    selected_notes=[note for note in notes if not re.search(
        r'not selected|not an issue',note,re.I)]
    text='; '.join(selected_notes)
    if re.search(r'(?:source|gloss|English).*ambiguous|(?:do|does) not (?:fully )?disambiguate|'
                 r'not fully disambiguated|exact.*(?:uncertain|unresolved)|'
                 r'nuance unresolved|valency.*(?:uncertain|mismatch)',text,re.I):
        return 'Selected source gloss or argument-frame ambiguity needs targeted evidence/adjudication'
    if HARD.search(text):
        return 'Genuine aspect, subject-scope, missing-definition or pronominal uncertainty'
    return None


def plan():
    if PLAN.exists():
        return read(PLAN)
    current={r['entry_id'] for r in read(paid.DEST.parent/'lexicon.json')['records']}
    inventory=read(paid.ROOT/'corpus/inventory.json')['entries'][:3431]
    matches={r['id']:r for r in read(paid.DEST.parent/'matches.json')['entries']}
    held={}
    for path in sorted(paid.DEST.glob('*-escalations.json')):
        for row in read(path).get('entries',[]):
            identity=row.get('entry_id')
            if identity and identity not in current:
                held[identity]={**row,'originalBatch':path.name.removesuffix('-escalations.json'),
                                'originalEscalationHash':fingerprint(row)}
    rows=[]
    for entry in inventory:
        if entry['id'] not in held:
            continue
        row=held[entry['id']]
        evidence=paid.load_evidence(paid.DEST,paid.load_job(paid.DEST,row['originalBatch']),row['originalBatch'])['entries'].get(entry['lemma'],[])
        reason=routine_route(row,matches[entry['id']],evidence)
        rows.append({**row,'route':'hold' if reason else 'fresh-routine',
                     'routeReason':reason or 'Fresh source-only learner-sense and argument-frame decision; independent review required'})
    routine=[r for r in rows if r['route']=='fresh-routine']
    size=GENERATION_BATCH_SIZE
    batches=[{'name':f'lexical-recovery-{i//size+1:03d}','entries':routine[i:i+size]} for i in range(0,len(routine),size)]
    result={'ticket':'app-5u1.2.2.5','createdOn':'2026-11-22','policy':POLICY,
            'originalsPreserved':True,'counts':dict(Counter(r['route'] for r in rows)),
            'entries':rows,'batches':batches}
    atomic_write(PLAN,result)
    return result


def prepare(batch):
    name=batch['name']
    current={r['entry_id'] for r in read(paid.DEST.parent/'lexicon.json')['records']}
    selected=[r for r in batch['entries'] if r['entry_id'] not in current and r['route']=='fresh-routine']
    require(selected,'No unimported recovery entries')
    paid.prepare([r['lemma'] for r in selected],name)
    job=paid.load_job(paid.DEST,name)
    job['body']['messages'][0]['content'] += POLICY
    bound=len(canonical(job['body']))+4096
    job.update(inputTokenBound=bound,maxCostUSD=(bound*.15+8192*.60)/1e6,
               recoveryOrigin={r['entry_id']:{'batch':r['originalBatch'],
                   'escalationHash':r['originalEscalationHash']} for r in selected})
    paid.save_prepared(paid.DEST,name,job)


def run(max_batches):
    workflow=plan(); completed=[]
    for batch in workflow['batches'][:max_batches]:
        name=batch['name']; state_path=paid.DEST/(name+'-status.json')
        state=read(state_path) if state_path.exists() else {'name':name}
        if state.get('state') in ('reviewed','triage-held','technical-failure-preserved'):
            continue
        def checkpoint(stage,**extra):
            if stage!='held':
                state.pop('error',None)
            state.update(state=stage,**extra);atomic_write(state_path,state)
            print(json.dumps({'batch':name,**state}),flush=True)
        try:
            if not (paid.DEST/(name+'-job.json')).exists():
                if not any(r['route']=='fresh-routine' for r in batch['entries']):
                    checkpoint('triage-held',unresolved=len(batch['entries']))
                    continue
                checkpoint('preparing')
                prepare(batch)
            if not (paid.DEST/(name+'-response.json')).exists():
                if (paid.DEST/(name+'.reserved')).exists():
                    checkpoint('held',error='uncertain reservation; no automatic retry')
                    return completed
                checkpoint('generating')
                paid.dispatch(name)
            checkpoint('importing')
            integrate(name,allow_missing=True)
            records=read(paid.DEST/(name+'-records.json'))['records']
            verdicts=Counter()
            for index,group in enumerate(compact_review.review_groups(records),1):
                review_name=f'{name}-review-{index:02d}'
                if not (paid.DEST/(review_name+'-job.json')).exists():
                    compact_review.prepare(name,review_name,[r['entry_id'] for r in group])
                if not (paid.DEST/(review_name+'-response.json')).exists():
                    if (paid.DEST/(review_name+'.reserved')).exists():
                        checkpoint('held',error='uncertain review reservation; no automatic retry',review=review_name)
                        return completed
                    checkpoint('reviewing',review=review_name)
                    paid.dispatch(review_name)
                artifact=compact_review.review_artifact(review_name)
                preflight_review(artifact,paid.DEST.parent)
                atomic_write(paid.DEST.parent/'review-evidence'/(review_name+'.json'),artifact)
                verdicts.update(r['verdict'] for r in artifact['decisions'])
                verdicts['pending']+=len(artifact['pending'])
            escalation_path=paid.DEST/(name+'-escalations.json')
            checkpoint('reviewed',imported=len(records),verdicts=dict(verdicts),
                       unresolved=len({row['entry_id'] for row in read(escalation_path)['entries']}) if escalation_path.exists() else 0,
                       remainingUSD=remaining(paid.DEST,'app-5u1.2.2.5'))
            completed.append(state.copy())
        except Exception as error:
            checkpoint('held',error=type(error).__name__+': '+str(error))
            # Lexical unresolved cases are ordinary saved per-entry outcomes.
            # An unexpected transport, binding, import or review failure may be
            # systematic: stop this run before creating another paid attempt.
            return completed
    return completed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['plan','run'])
    parser.add_argument('--max-batches',type=int,default=999)
    args=parser.parse_args()
    if args.action=='plan':
        print(plan()['counts'])
    else:
        run(args.max_batches)
        for batch in plan()['batches'][:args.max_batches]:
            path=paid.DEST/(batch['name']+'-status.json')
            if path.exists() and read(path).get('state')=='held':
                raise SystemExit(1)


if __name__=='__main__':
    main()
