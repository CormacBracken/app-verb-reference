"""Deterministic exact source import of saved routine lexical decisions.

Existing entries are controls only. Restricted, pronominal, missing-form and
multi-paradigm entries are escalated instead of receiving inferred forms.
"""
import argparse
import copy
import subprocess
from pathlib import Path
from tooling.corpus.common import read, write, fingerprint
from tooling.production import importer
from tooling.production.enrichment import DEST, ROOT, saved_batch, request_hash
from tooling.production.runner import input_units, expand_production_entry, atomic_write


def integrate(name, allow_missing=False):
    generated,evidence,expected=saved_batch(name)
    decisions = generated['records']
    disposition_path=DEST/(name+'-dispositions.json')
    if disposition_path.exists():
        dispositions=read(disposition_path)
        if dispositions['generatedDecisionsHash'] != fingerprint({'records':decisions}):
            raise ValueError('Stale disposition')
        decisions=copy.deepcopy(decisions)
        for decision in decisions:
            for disposition in dispositions['decisions']:
                if disposition['entry_id']==decision['entry_id']:
                    if disposition['originalUnresolved'] != decision['unresolved'] or not disposition['reason']:
                        raise ValueError('Invalid disposition')
                    decision['unresolved']=disposition['unresolved']
    requested = __import__('json').loads(expected['body']['messages'][1]['content'])
    actual={(x['entry_id'],x['lemma']) for x in decisions}
    wanted={(x['entry_id'],x['lemma']) for x in requested}
    if (len(actual)!=len(decisions) or not actual<=wanted
            or (not allow_missing and actual!=wanted)):
        raise ValueError('Missing/extra/duplicate enrichment identity')
    lexicon = read(ROOT/'corpus/production/lexicon.json')
    existing = {x['entry_id']: x for x in lexicon['records']}
    template = next(x for x in lexicon['records'] if x['lemma']=='hablar')
    inventory = {x['id']:x for x in read(ROOT/'corpus/inventory.json')['entries']}
    matches = {x['id']:x for x in read(ROOT/'corpus/production/matches.json')['entries']}
    new = [x for x in decisions if x['entry_id'] not in existing]
    saved_records = DEST/(name+'-records.json')
    if not new and saved_records.exists():
        # Replaying an imported batch must retain its original source tables,
        # generated records and escalations, including later corrected entries.
        print(read(saved_records)['summaries'])
        return
    escalation_path=DEST/(name+'-escalations.json')
    escalations=read(escalation_path)['entries'] if escalation_path.exists() else []
    for identity,lemma in wanted-actual:
        if not any(e['entry_id']==identity for e in escalations):
            escalations.append({'entry_id':identity,'lemma':lemma,
                'reason':'Generation omitted requested identity; original response preserved, no automatic retry'})
    for item in list(new):
        link_holds = [link for link in evidence.get('links',{}).get(item['lemma'],[]) if link['status'] != 'verified']
        if link_holds:
            escalations.append({'entry_id':item['entry_id'],'lemma':item['lemma'],
                 'reason':'Linked dictionary evidence is missing or ambiguous', 'linkedEvidence':link_holds,
                 'unresolved':item['unresolved']})
            new.remove(item)
            continue
        if item['unresolved'] or item['lemma'].endswith('se') or matches[item['entry_id']]['status']!='exact-match':
            escalations.append({'entry_id':item['entry_id'],'lemma':item['lemma'],
                 'reason':'Unresolved, pronominal or source-gap case requires escalation','unresolved':item['unresolved']})
            new.remove(item)
    write(DEST/(name+'-escalations.json'),{'entries':escalations})
    importer.LEMMAS=tuple(x['lemma'] for x in new)
    try:
        tables=importer.source_tables(ROOT) if new else {}
    except (ValueError, RuntimeError, subprocess.CalledProcessError):
        tables={}
        for item in new:
            importer.LEMMAS=(item['lemma'],)
            try:
                tables.update(importer.source_tables(ROOT))
            except (ValueError, RuntimeError, subprocess.CalledProcessError) as error:
                escalations.append({'entry_id':item['entry_id'],'lemma':item['lemma'],
                                    'reason':'Source import failed: '+str(error)})
        write(DEST/(name+'-escalations.json'),{'entries':escalations})
    current_lemmas=set(tables)
    tables_path=DEST/(name+'-source-tables.json')
    if tables_path.exists():
        tables={**read(tables_path),**tables}
    write(DEST/(name+'-source-tables.json'), tables)
    assignments=read(ROOT/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json')
    definitions_hash=__import__('hashlib').sha256((ROOT/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json').read_bytes()).hexdigest()
    rules=read(ROOT/'corpus/production/rules.json')
    templates=read(ROOT/'corpus/production/templates.json')
    requirements=read(ROOT/'corpus/requirements.json')
    records=[]; units={}; summaries=[]
    def save_progress():
        previous=read(saved_records) if saved_records.exists() else {}
        saved_by_id={r['entry_id']:r for r in previous.get('records',[])}
        saved_by_id.update({r['entry_id']:r for r in records})
        saved_summaries={r['lemma']:r for r in previous.get('summaries',[])}
        saved_summaries.update({r['lemma']:r for r in summaries})
        atomic_write(saved_records,{'records':list(saved_by_id.values()),
               'inputUnits':{**previous.get('inputUnits',{}),**units},
               'summaries':list(saved_summaries.values()),
               'controls':previous.get('controls',[x for x in decisions if x['entry_id'] in existing])})

    for decision in new:
        lemma=decision['lemma']; identity=decision['entry_id']
        if lemma not in current_lemmas:
            continue
        if inventory[identity]['lemma'] != lemma or lemma not in evidence['entries']:
            raise ValueError('Unbound lexical identity/evidence')
        record=copy.deepcopy(template)
        record.update(entry_id=identity,lemma=lemma,base_lemma=lemma,version='production-enrichment-1',
                      paradigm='source-attested',english=decision['english'],senses=decision['senses'],
                      usage_restrictions=decision['usage_restrictions'],unresolved=decision['unresolved'],
                      forms={},overrides={},gloss_overrides={})
        regions=tables[lemma]; table=regions['castellano']['conjugation']; forms=record['forms']
        for category,(mood,*keys) in importer.CATEGORIES.items():
            forms[category]={subject:list(dict.fromkeys(table[mood][key][i] for key in keys)) for i,subject in enumerate(importer.SUBJECTS)}
            forms[category]['vos']=list(dict.fromkeys(regions['voseo']['conjugation'][mood][key][1] for key in keys))
        for category,key in [('affirmative-command','Afirmativo'),('negative-command','Negativo')]:
            forms[category]={subject:[regions[region]['conjugation']['Imperativo'][key][i]] for subject,region,i in
                             [('tu','castellano',1),('vos','voseo',1),('usted','formal',1),('nosotros','castellano',3),('vosotros','castellano',4),('ustedes','formal',4)]}
        for category,key in [('infinitive','Infinitivo'),('gerund','Gerundio'),('participle','Participio')]:
            forms[category]=[table['Impersonal'][key]]
        if any(f=='-' for supplied in forms.values() for variants in (supplied.values() if isinstance(supplied,dict) else [supplied]) for f in variants):
            escalations.append({'entry_id':identity,'lemma':lemma,'reason':'Source missing form; targeted escalation required'})
            write(DEST/(name+'-escalations.json'),{'entries':escalations})
            continue
        record['principal_parts']={'gerund':forms['gerund'][0],'participle':forms['participle'][0],
                                   'future_stem':table['Indicativo']['FuturoImperfecto'][0][:-1]}
        record['provenance'].update(assignment=assignments[lemma],assignment_key=lemma,
              definitions_sha256=definitions_hash,evidence='corpus/production/'+DEST.name+'/'+name+'-source-tables.json#'+lemma,
              lexical_evidence=('corpus/production/'+DEST.name+'/'+name+'-job.json#evidenceRef' if expected.get('storageVersion') else 'corpus/production/'+DEST.name+'/'+name+'-evidence.json#entries/'+lemma),
              lexical_decisions='Umans DeepSeek v4.1 Flash 1017 low effort, saved compact enrichment; generation is not approval.',
              generation_request_hash=request_hash(expected))
        for use in requirements['build']['requiredUses']:
            if use.get('subjectId')=='es:nosotros' and use['categoryId'] in ('es:affirmative-command','es:negative-command'):
                record['gloss_overrides'][use['useId']]=['let us '+('not ' if use['categoryId']=='es:negative-command' else '')+record['english']['base']+'!']
        result=expand_production_entry(record,requirements,rules,templates)
        if result['unresolved']:
            escalations.append({'entry_id':identity,'lemma':lemma,'reason':'Expansion unresolved','unresolved':result['unresolved']})
            write(DEST/(name+'-escalations.json'),{'entries':escalations})
            continue
        write(DEST/(name+'-'+lemma+'-candidate.json'),result['candidate'])
        units[lemma]=input_units(record,rules,templates,requirements)
        records.append(record)
        summaries.append({'lemma':lemma,'candidateHash':fingerprint(result['candidate'])})
        escalations[:]=[e for e in escalations if e['entry_id']!=identity]
        atomic_write(escalation_path,{'entries':escalations})
        save_progress()
        lexicon['records'].append(record)
        atomic_write(ROOT/'corpus/production/lexicon.json',lexicon)
    save_progress()
    print(summaries)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('name')
    from tooling.production import enrichment as paid
    parser.add_argument('--cohort',choices=paid.COHORTS,default='highest-frequency')
    args=parser.parse_args()
    paid.configure_cohort(args.cohort); DEST=paid.DEST
    integrate(args.name)
