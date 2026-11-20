"""Offline bounded recovery batch generator; no review or output writes.
Run from app: python corpus/production/recovery-generation.py
"""
import copy
import gzip
import hashlib
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tooling.production import importer
from tooling.corpus.common import fingerprint

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'corpus/production'
LEXICAL = {'cantar': ('sing', 'sings', 'sang', 'sung', 'singing'),
           'bailar': ('dance', 'dances', 'danced', 'danced', 'dancing'),
           'beber': ('drink', 'drinks', 'drank', 'drunk', 'drinking')}
def read(path):
    return json.loads(path.read_text())
def save(name, value):
    (DEST / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
def main():
    inventory = read(ROOT/'corpus/inventory.json')['entries']
    matches = {e['lemma']:e for e in read(DEST/'matches.json')['entries']}
    selected = [e for e in inventory if e['lemma'] in LEXICAL]
    assert len(selected)==3 and all(matches[e['lemma']]['status']=='exact-match' and matches[e['lemma']]['id']==e['id'] for e in selected)
    sources = read(DEST/'sources.json')
    archive = next(s['archive'] for s in sources['sources'] if s['id']=='kaikki-Spanish-local')
    archive_path = ROOT/archive['path']
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest()==archive['sha256']
    evidence = {}
    with gzip.open(archive_path,'rb') as stream:
        for number, line in enumerate(stream,1):
            entry = json.loads(line)
            lemma=entry.get('word')
            if lemma in LEXICAL and entry.get('pos')=='verb' and lemma not in evidence:
                sense=entry['senses'][0]
                evidence[lemma]={'id':matches[lemma]['id'], 'lemma':lemma,
                    'sourceId':'kaikki-Spanish-local','sourceUrl':f'https://en.wiktionary.org/wiki/{lemma}#Spanish',
                    'archiveSha256':archive['sha256'],'jsonlLine':number,
                    'jsonlLineSha256':hashlib.sha256(line).hexdigest(),
                    'sourceEntryFingerprint':fingerprint(entry),'sourceEntry':entry,
                    'selectedSenseIndex':0,'selectedSense':sense,
                    'license':'CC-BY-SA-4.0 and GFDL (Wiktionary text; entry-specific exceptions may apply)',
                    'attribution':'English Wiktionary contributors; extraction by Tatu Ylonen / Wiktextract, distributed by kaikki.org.',
                    'licenseNotice':'notices/ATTRIBUTION.md#kaikki--wiktionary'}
                if len(evidence)==3: break
    assert len(evidence)==3
    importer.LEMMAS=tuple(LEXICAL)
    tables=importer.source_tables(ROOT)
    save('recovery-source-tables.json',tables)
    save('recovery-source-evidence.json',{'schemaVersion':1,'sourceArchive':archive,
        'extractionMethod':'Exact word and pos=verb, first verb entry, zero-based sense index 0; original entry and selected sense unmodified. Original decompressed line SHA-256 includes newline.',
        'provenanceLimit':'Pinned local archive bytes; original download date, dump revision and extractor revision unknown.',
        'reviewStatus':'source-extracted; not independent approval','entries':evidence})
    lexicon=read(DEST/'lexicon.json')
    template=next(r for r in lexicon['records'] if r['lemma']=='hablar')
    definitions=ROOT/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
    assignments=read(definitions)
    uses=read(ROOT/'corpus/requirements.json')['build']['requiredUses']
    records=[]
    for entry in selected:
        lemma=entry['lemma']; regions=tables[lemma]; table=regions['castellano']['conjugation']
        record=copy.deepcopy(template)
        record.update(entry_id=entry['id'],lemma=lemma,base_lemma=lemma,version='production-recovery-lexical-1',
            paradigm='regular-'+lemma[-2:],english=dict(zip(('base','third','past','participle','gerund'),LEXICAL[lemma])),
            senses=[{'id':'core','meaning':'to '+LEXICAL[lemma][0]}],usage_restrictions=[],overrides={},gloss_overrides={})
        forms={}
        for category,(mood,*keys) in importer.CATEGORIES.items():
            forms[category]={subject:[table[mood][key][i] for key in keys] for i,subject in enumerate(importer.SUBJECTS)}
            forms[category]['vos']=[regions['voseo']['conjugation'][mood][key][1] for key in keys]
        for category,key in [('affirmative-command','Afirmativo'),('negative-command','Negativo')]:
            forms[category]={subject:[regions[region]['conjugation']['Imperativo'][key][i]] for subject,region,i in
                [('tu','castellano',1),('vos','voseo',1),('usted','formal',1),('nosotros','castellano',3),('vosotros','castellano',4),('ustedes','formal',4)]}
        for category,key in [('infinitive','Infinitivo'),('gerund','Gerundio'),('participle','Participio')]: forms[category]=[table['Impersonal'][key]]
        assert all(f!='-' for supplied in forms.values() for variants in (supplied.values() if isinstance(supplied,dict) else [supplied]) for f in variants)
        record['forms']=forms
        record['principal_parts']={'gerund':forms['gerund'][0],'participle':forms['participle'][0],'future_stem':table['Indicativo']['FuturoImperfecto'][0][:-1]}
        record['provenance'].update(assignment=assignments[lemma],assignment_key=lemma,
            evidence='corpus/production/recovery-source-tables.json#'+lemma,
            lexical_evidence='corpus/production/recovery-source-evidence.json#entries/'+lemma)
        for use in uses:
            if use.get('subjectId')=='es:nosotros' and use['categoryId'] in ('es:affirmative-command','es:negative-command'):
                record['gloss_overrides'][use['useId']]=['let us '+('not ' if use['categoryId']=='es:negative-command' else '')+LEXICAL[lemma][0]+'!']
        records.append(record)
    existing={r['entry_id']:r for r in lexicon['records']}
    for record in records:
        if record['entry_id'] in existing: assert record==existing[record['entry_id']], 'Refusing to overwrite changed lexical decisions'
        else: lexicon['records'].append(record)
    save('lexicon.json',lexicon)
    save('recovery-generation-records.json',{'schemaVersion':1,'status':'generation-only; independent review required','records':records})
    print([(r['lemma'],r['entry_id'],fingerprint(r)) for r in records])
if __name__=='__main__': main()
