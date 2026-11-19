"""Import a bounded, exact-identity source batch; expansion needs saved JSON only.

The upstream TypeScript is compiled into a temporary directory. No dependency
installation, network access, model calls, or source-file modification occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

LEMMAS = ('hablar', 'comer', 'vivir', 'tener', 'hacer')
ENGLISH = {
    'hablar': ('speak', 'speaks', 'spoke', 'spoken', 'speaking'),
    'comer': ('eat', 'eats', 'ate', 'eaten', 'eating'),
    'vivir': ('live', 'lives', 'lived', 'lived', 'living'),
    'tener': ('have', 'has', 'had', 'had', 'having'),
    'hacer': ('do', 'does', 'did', 'done', 'doing'),
}
CATEGORIES = {
    'present': ('Indicativo', 'Presente'),
    'preterite': ('Indicativo', 'PreteritoIndefinido'),
    'imperfect': ('Indicativo', 'PreteritoImperfecto'),
    'future': ('Indicativo', 'FuturoImperfecto'),
    'conditional': ('Indicativo', 'CondicionalSimple'),
    'present-subjunctive': ('Subjuntivo', 'Presente'),
    'imperfect-subjunctive': ('Subjuntivo', 'PreteritoImperfectoRa', 'PreteritoImperfectoSe'),
    'future-subjunctive': ('Subjuntivo', 'FuturoImperfecto'),
}
SUBJECTS = ('yo', 'tu', 'el', 'nosotros', 'vosotros', 'ellos')


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def source_tables(root: Path) -> dict:
    source = root / 'corpus/sources/conjugate-esp/upstream'
    script = '''const c=new(require(process.argv[1]).Conjugator)();
const out={};for(const lemma of JSON.parse(process.argv[2])) {
 out[lemma]={};for(const region of ['castellano','voseo','formal']) {
  const result=c.conjugateSync(lemma,region);
  if(!Array.isArray(result)||!result.length) throw Error(lemma+': missing source result');
  const personal=result.filter(x=>!x.info.defective);
  if(personal.length!==1) throw Error(lemma+': ambiguous personal source result');
  out[lemma][region]={...personal[0],source_results:result};
 }} console.log(JSON.stringify(out));'''
    with tempfile.TemporaryDirectory(prefix='verb-import-') as tmp:
        subprocess.run(['tsc', '--module', 'Node16', '--moduleResolution', 'Node16',
                        '--outDir', tmp, '--declaration', 'false', '--declarationMap', 'false',
                        '--sourceMap', 'false'], cwd=source, check=True, capture_output=True, text=True)
        env = dict(os.environ, NODE_PATH=str(source / 'node_modules'))
        result = subprocess.run(['node', '-e', script, str(Path(tmp) / 'index.js'), json.dumps(LEMMAS)],
                                env=env, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def import_records(root: Path, tables: dict | None = None) -> list[dict]:
    tables = tables if tables is not None else source_tables(root)
    inventory = read(root / 'corpus/inventory.json')['entries']
    requirements = read(root / 'corpus/requirements.json')['build']['requiredUses']
    definitions = root / 'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
    assignment_data = read(definitions)
    records = []
    for entry in inventory:
        lemma = entry['lemma']
        if lemma not in LEMMAS:
            continue
        regions = tables[lemma]
        table = regions['castellano']['conjugation']
        forms = {}
        for category, (mood, *keys) in CATEGORIES.items():
            forms[category] = {subject: [table[mood][key][index] for key in keys]
                               for index, subject in enumerate(SUBJECTS)}
            forms[category]['vos'] = [regions['voseo']['conjugation'][mood][key][1] for key in keys]
        for category, key in [('affirmative-command', 'Afirmativo'), ('negative-command', 'Negativo')]:
            forms[category] = {subject: [regions[region]['conjugation']['Imperativo'][key][index]]
                                  for subject, region, index in [('tu','castellano',1), ('vos','voseo',1),
                                    ('usted','formal',1), ('nosotros','castellano',3),
                                    ('vosotros','castellano',4), ('ustedes','formal',4)]}
        for category, key in [('infinitive','Infinitivo'), ('gerund','Gerundio'), ('participle','Participio')]:
            forms[category] = [table['Impersonal'][key]]
        if any(form == '-' for supplied in forms.values()
               for variants in (supplied.values() if isinstance(supplied,dict) else [supplied]) for form in variants):
            raise ValueError(f'{lemma}: unhandled upstream missing form')
        record = {
            'entry_id': entry['id'], 'lemma': lemma, 'version': 'production-lexical-1',
            'base_lemma': lemma, 'pronominal': False, 'paradigm': 'regular-'+lemma[-2:],
            'english': dict(zip(('base','third','past','participle','gerund'), ENGLISH[lemma])),
            'principal_parts': {'gerund':table['Impersonal']['Gerundio'], 'participle':table['Impersonal']['Participio']},
            'forms': forms, 'overrides': {}, 'gloss_overrides': {},
            'impersonal': {'kind':'absence', 'explanation':
                'In this lexical use the verb has a grammatical subject; no dedicated subjectless impersonal form applies. An omitted or generic subject is still a subject.'},
            'senses': [{'id':'core', 'meaning': {'hablar':'to speak; to talk', 'comer':'to eat',
                'vivir':'to live (be alive or reside)', 'tener':'to have; to possess', 'hacer':'to do; to make'}[lemma]}],
            'usage_restrictions': [], 'status':'ready_for_independent_review', 'unresolved':[],
            'provenance': {'kind':'source_attested', 'source_assignments_imported':True,
                'source_id':'conjugate-esp', 'source_version':'2.4.0', 'assignment':assignment_data[lemma].get('N') if isinstance(assignment_data[lemma],dict) else assignment_data[lemma],
                'assignment_key':lemma+'.N' if isinstance(assignment_data[lemma],dict) else lemma, 'definitions_sha256':hashlib.sha256(definitions.read_bytes()).hexdigest(),
                'lexical_evidence':'corpus/production/lexical-evidence.json#'+lemma,
                'orthography':'2010', 'regions':['castellano','voseo','formal'],
                'evidence':'corpus/production/source-tables.json#'+lemma,
                'lexical_decisions':'Locally authored learner English lexical forms and sense scope; independent review required.'}}
        record['principal_parts']['future_stem'] = table['Indicativo']['FuturoImperfecto'][0][:-1]
        for use in requirements:
            if use.get('subjectId') == 'es:nosotros':
                if use['categoryId'] == 'es:affirmative-command':
                    record['gloss_overrides'][use['useId']] = ['let us '+record['english']['base']+'!']
                elif use['categoryId'] == 'es:negative-command':
                    record['gloss_overrides'][use['useId']] = ['let us not '+record['english']['base']+'!']
        if lemma == 'tener':
            record['usage_restrictions'] = ['Possession uses have/had; age, sensations and tener que + infinitive need context-specific English constructions.']
            for use in requirements:
                cat = use['categoryId'].split(':')[-1]
                subject = use.get('subjectId','').split(':')[-1]
                if subject and cat == 'imperfect':
                    record['gloss_overrides'][use['useId']] = [f"{{subject}} used to have".format(subject={'yo':'I','tu':'you (informal singular)','vos':'you (Rioplatense voseo)','el':'he/she','usted':'you (formal singular)','nosotros':'we','vosotros':'you (plural, Spain)','ellos':'they','ustedes':'you (plural)'}[subject])]
        if lemma == 'hacer':
            record['usage_restrictions'] = ['Personal uses: do or make, according to context. Impersonal weather and elapsed-time constructions take third-person singular. The subjectless glosses exemplify hace frío (it is cold).']
            weather = {'present':'it is cold','preterite':'it was cold','imperfect':'it was cold (ongoing or habitual)',
                'future':'it will be cold','conditional':'it would be cold','present-perfect':'it has been cold',
                'pluperfect':'it had been cold','future-perfect':'it will have been cold','conditional-perfect':'it would have been cold',
                'preterite-anterior':'it had been cold (immediately before another past event)',
                'present-subjunctive':'that it be cold','imperfect-subjunctive':'if it were cold; that it was cold',
                'present-perfect-subjunctive':'that it has been cold','pluperfect-subjunctive':'if it had been cold',
                'future-subjunctive':'if/when it should be cold (rare)',
                'future-perfect-subjunctive':'if/when it should have been cold (rare)'}
            record.pop('impersonal')
            for use in requirements:
                cat = use['categoryId'].split(':')[-1]
                if 'subjectId' not in use and cat in weather:
                    # Third-singular morphology; cold is a lexical complement, not part of the conjugated verb.
                    if cat in forms:
                        variants = forms[cat]['el']
                    else:
                        compound_keys = {'present-perfect':('Indicativo','PreteritoPerfecto'), 'pluperfect':('Indicativo','PreteritoPluscuamperfecto'), 'future-perfect':('Indicativo','FuturoPerfecto'), 'conditional-perfect':('Indicativo','CondicionalCompuesto'), 'preterite-anterior':('Indicativo','PreteritoAnterior'), 'present-perfect-subjunctive':('Subjuntivo','PreteritoPerfecto'), 'pluperfect-subjunctive':('Subjuntivo','PreteritoPluscuamperfectoRa','PreteritoPluscuamperfectoSe'), 'future-perfect-subjunctive':('Subjuntivo','FuturoPerfecto')}
                        mood,*keys = compound_keys[cat]
                        variants = [table[mood][key][2] for key in keys]
                    record['overrides'][use['useId']] = {'forms':variants, 'glosses':[weather[cat]]}
        records.append(record)
    return records


def build_inputs(root: Path, destination: Path | None = None) -> dict:
    destination = destination or root / 'corpus/production'
    destination.mkdir(parents=True, exist_ok=True)
    tables = source_tables(root)
    records = import_records(root, tables)
    rules = read(root / 'corpus/benchmark/rules.json')
    rules.update(version='production-rules-1', review_status='pending_independent_review',
                 authorship='Inherited deterministic benchmark constructions; lexical simple forms imported from pinned conjugate-esp. Shared constructions pending independent production review.')
    templates = read(root / 'corpus/benchmark/templates.json')
    templates.update(version='production-templates-2', review_status='pending_independent_review',
                     required_lexical_gloss_overrides=[
                         {'category':'affirmative-command', 'subject':'nosotros'},
                         {'category':'negative-command', 'subject':'nosotros'}])
    # Spanish imperfect subjunctives can express nonpast hypothetical meaning.
    templates['categories']['imperfect-subjunctive'] = ['that {subject} {past}', 'if {subject} {past}']
    templates['categories']['affirmative-command'] = ['{base}! ({subject})']
    artifacts = {'lexicon':{'schema_version':1,'version':'production-lexicon-1','status':'pending_independent_review','records':records},
                 'rules':rules, 'templates':templates, 'source-tables':tables}
    for name, value in artifacts.items():
        (destination / (name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    return artifacts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    build_inputs(args.root)
