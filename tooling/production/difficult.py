"""Generate isolated difficult lexical inputs from pinned local evidence.

Run python -m tooling.production.difficult. Writes difficult-* artifacts only;
never imports into the shared lexicon or writes approvals. Unknown semantic
applicability remains explicitly pending instead of becoming absence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tooling.corpus.common import read, fingerprint
from tooling.production.importer import CATEGORIES, SUBJECTS
from tooling.production.runner import expand_production_entry, input_units, atomic_write

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'corpus/production/highest-frequency'
LEMMAS = ('ser', 'estar', 'poder', 'haber')
COMMANDS = (('tu','castellano',1), ('vos','voseo',1), ('usted','formal',1),
            ('nosotros','castellano',3), ('vosotros','castellano',4), ('ustedes','formal',4))
COMPOUNDS = {
    'present-perfect': ('Indicativo','PreteritoPerfecto'),
    'pluperfect': ('Indicativo','PreteritoPluscuamperfecto'),
    'preterite-anterior': ('Indicativo','PreteritoAnterior'),
    'future-perfect': ('Indicativo','FuturoPerfecto'),
    'conditional-perfect': ('Indicativo','CondicionalCompuesto'),
    'present-perfect-subjunctive': ('Subjuntivo','PreteritoPerfecto'),
    'pluperfect-subjunctive': ('Subjuntivo','PreteritoPluscuamperfectoRa','PreteritoPluscuamperfectoSe'),
    'future-perfect-subjunctive': ('Subjuntivo','FuturoPerfecto'),
}
NONFINITE = ('infinitive','gerund','participle','compound-infinitive','compound-gerund')
WORKER = {
    'configured_model': 'gpt-6.1-sol', 'configured_reasoning_effort': 'medium',
    'configuration_evidence': 'Parent confirmed explicit model=gpt-6.1-sol, reasoning_effort=medium, fork_turns=none spawn arguments in collaboration message on 2026-11-21.',
    'runtime_verification': 'Child runtime exposes no independent model/effort metadata; configuration is recorded, not independently attested runtime identity.',
    'real_tool_access_verified': True, 'external_api_calls': 0,
    'account_tokens_and_cost': 'Unknown; not reported as zero.',
}
PRIMARY = {
    'temporal-weather': {'url':'https://temporalweb.asale.org/gramática/sintaxis/impersonales-no-reflejas-ii-impersonales-con-los-verbos-haber-hacer-ser-estar-e-ir', 'section':'NGLE 41.6p–q', 'accessed':'2026-11-21'},
    'haber': {'url':'https://www.rae.es/dpd/haber', 'section':'DPD haber 1, 3–4', 'accessed':'2026-11-21'},
    'poder': {'url':'https://www.rae.es/dpd/poder', 'section':'DPD poder 3', 'accessed':'2026-11-21'},
    'modal-commands': {'url':'https://ifdcvm-slu.infd.edu.ar/sitio/upload/RAEManualdelaNuevaGramaticadelaLenguaEspanola.pdf', 'section':'RAE/ASALE Manual NGLE 42.2.2e–f (authoritative primary text hosted by educational institution)', 'accessed':'2026-11-21'},
}


def be_gloss(category, subject, labels, complement='…'):
    label = labels[subject]
    third = subject == 'el'
    present = 'am' if subject == 'yo' else 'is' if third else 'are'
    past = 'was' if subject in ('yo','el') else 'were'
    have = 'has' if third else 'have'
    tail = ' ' + complement
    values = {
        'present': [f'{label} {present}{tail}'],
        'preterite': [f'{label} {past}{tail} (bounded past event or state)'],
        'imperfect': [f'{label} {past}{tail} (ongoing or habitual past state)'],
        'future': [f'{label} will be{tail}'],
        'conditional': [f'{label} would be{tail}'],
        'present-perfect': [f'{label} {have} been{tail}'],
        'pluperfect': [f'{label} had been{tail}'],
        'preterite-anterior': [f'{label} had been{tail} (immediately before another past event; literary)'],
        'future-perfect': [f'{label} will have been{tail}'],
        'conditional-perfect': [f'{label} would have been{tail}'],
        'present-subjunctive': [f'that {label} be{tail}'],
        'imperfect-subjunctive': [f'if {label} were{tail}', f'that {label} {past}{tail} (past subordinate context)'],
        'present-perfect-subjunctive': [f'that {label} {have} been{tail}'],
        'pluperfect-subjunctive': [f'if {label} had been{tail}', f'that {label} had been{tail}'],
        'future-subjunctive': [f'if/when {label} should be{tail} (rare)'],
        'future-perfect-subjunctive': [f'if/when {label} should have been{tail} (rare)'],
        'affirmative-command': [('let us be' if subject == 'nosotros' else 'be') + tail + '!'],
        'negative-command': [('let us not be' if subject == 'nosotros' else 'do not be') + tail + '!'],
    }
    return values[category]


def poder_gloss(category, subject, labels):
    label = labels[subject]
    third = subject == 'el'
    have = 'has' if third else 'have'
    present = 'am' if subject == 'yo' else 'is' if third else 'are'
    past = 'was' if subject in ('yo','el') else 'were'
    values = {
        'present': [f'{label} can …', f'{label} {present} able to …'],
        'preterite': [f'{label} {past} able to … (on a particular occasion)'],
        'imperfect': [f'{label} could … (ongoing or habitual ability)'],
        'future': [f'{label} will be able to …'],
        'conditional': [f'{label} would be able to …', f'{label} could … (conditional possibility)'],
        'present-perfect': [f'{label} {have} been able to …'],
        'pluperfect': [f'{label} had been able to …'],
        'preterite-anterior': [f'{label} had been able to … (immediately before another past event; literary)'],
        'future-perfect': [f'{label} will have been able to …'],
        'conditional-perfect': [f'{label} would have been able to …'],
        'present-subjunctive': [f'that {label} be able to …'],
        'imperfect-subjunctive': [f'if {label} were able to …', f'that {label} {past} able to … (past subordinate context)'],
        'present-perfect-subjunctive': [f'that {label} {have} been able to …'],
        'pluperfect-subjunctive': [f'if {label} had been able to …', f'that {label} had been able to …'],
        'future-subjunctive': [f'if/when {label} should be able to … (rare)'],
        'future-perfect-subjunctive': [f'if/when {label} should have been able to … (rare)'],
    }
    return values[category]


def haber_gloss(category, subject, labels):
    label = labels[subject]
    have = 'has' if subject == 'el' else 'have'
    # Simple personal forms are the perfect auxiliary with an open participle.
    # Do not gloss he as possession, or mechanically turn it into "I have had".
    values = {
        'present': f'{label} {have} … (perfect auxiliary; followed by a past participle)',
        'preterite': f'{label} had … (auxiliary in the literary preterite anterior; followed by a past participle)',
        'imperfect': f'{label} had … (pluperfect auxiliary; followed by a past participle)',
        'future': f'{label} will have … (future perfect auxiliary; followed by a past participle)',
        'conditional': f'{label} would have … (conditional perfect auxiliary; followed by a past participle)',
        'present-subjunctive': f'that {label} {have} … (perfect subjunctive auxiliary; followed by a past participle)',
        'imperfect-subjunctive': f'if {label} had … (pluperfect subjunctive auxiliary; followed by a past participle)',
        'future-subjunctive': f'if/when {label} should have … (rare perfect auxiliary; followed by a past participle)',
    }
    return [values[category]]


def existential_gloss(category):
    values = {
        'present': ['there is …', 'there are …'],
        'preterite': ['there was … (bounded past occurrence)', 'there were … (bounded past occurrence)'],
        'imperfect': ['there was … (ongoing or habitual past situation)', 'there were … (ongoing or habitual past situation)'],
        'future': ['there will be …'], 'conditional': ['there would be …'],
        'present-perfect': ['there has been …', 'there have been …'], 'pluperfect': ['there had been …'],
        'preterite-anterior': ['there had been … (immediately before another past event; literary)'],
        'future-perfect': ['there will have been …'], 'conditional-perfect': ['there would have been …'],
        'present-subjunctive': ['that there be …'],
        'imperfect-subjunctive': ['if there were …', 'that there was … (past subordinate context)', 'that there were … (past subordinate context)'],
        'present-perfect-subjunctive': ['that there has been …', 'that there have been …'],
        'pluperfect-subjunctive': ['if there had been …', 'that there had been …'],
        'future-subjunctive': ['if/when there should be … (rare)'],
        'future-perfect-subjunctive': ['if/when there should have been … (rare)'],
    }
    return values[category]


def generate_records():
    tables = read(DEST/'difficult-source-tables.json')
    evidence = read(DEST/'difficult-source-evidence.json')
    inventory = {x['lemma']:x for x in read(ROOT/'corpus/inventory.json')['entries']}
    requirements = read(ROOT/'corpus/requirements.json')
    templates = read(ROOT/'corpus/production/templates.json')
    labels = templates['subjects']
    definitions_path = ROOT/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
    definitions = read(definitions_path)
    meanings = {
        'ser': 'to be (identity, classification, characteristics or event time/location); also the passive auxiliary',
        'estar': 'to be (state, condition or location); some states are lasting, so this does not simply mean temporary being',
        'poder': 'to be able to; can (ability, permission or possibility according to context)',
        'haber': 'to have (perfect auxiliary); there be (impersonal existence); also haber de + infinitive (formal obligation)',
    }
    records = []
    for lemma in LEMMAS:
        raw = evidence[lemma]['rawLine']
        assert hashlib.sha256(raw.encode()).hexdigest() == evidence[lemma]['lineSha256']
        assert json.loads(raw)['word'] == lemma
        regions = tables[lemma]
        table = regions['castellano']['conjugation']
        forms = {}
        for category,(mood,*keys) in {**CATEGORIES, **COMPOUNDS}.items():
            forms[category] = {subject:list(dict.fromkeys(table[mood][key][i] for key in keys)) for i,subject in enumerate(SUBJECTS)}
            forms[category]['vos'] = list(dict.fromkeys(regions['voseo']['conjugation'][mood][key][1] for key in keys))
        for category,key in [('affirmative-command','Afirmativo'),('negative-command','Negativo')]:
            forms[category] = {subject:[regions[region]['conjugation']['Imperativo'][key][i]] for subject,region,i in COMMANDS}
        for category,key in [('infinitive','Infinitivo'),('gerund','Gerundio'),('participle','Participio')]:
            forms[category] = [table['Impersonal'][key]]
        assert not any(f=='-' for supplied in forms.values() for variants in (supplied.values() if isinstance(supplied,dict) else [supplied]) for f in variants)
        english = ('be','is','was','been','being') if lemma in ('ser','estar') else ('be able to …','is able to …','was able to …','been able to …','being able to …') if lemma=='poder' else ('have','has','had','had','having')
        record = {
            'entry_id':inventory[lemma]['id'], 'lemma':lemma,
            'version':'production-difficult-lexical-2', 'base_lemma':lemma,
            'pronominal':False, 'paradigm':'source-attested',
            'english':dict(zip(('base','third','past','participle','gerund'),english)),
            'principal_parts':{'gerund':forms['gerund'][0],'participle':forms['participle'][0],
                               'future_stem':table['Indicativo']['FuturoImperfecto'][0][:-1]},
            'forms':forms, 'overrides':{}, 'gloss_overrides':{},
            'senses':[{'id':'learner-core','meaning':meanings[lemma]}],
            'usage_restrictions':[], 'status':'incomplete_pending_targeted_review', 'unresolved':[],
            'provenance':{
                'kind':'source_attested_morphology_with_authored_scoped_english',
                'source_assignments_imported':True, 'source_id':'conjugate-esp', 'source_version':'2.4.0',
                'assignment':definitions[lemma], 'assignment_key':lemma,
                'definitions_sha256':hashlib.sha256(definitions_path.read_bytes()).hexdigest(),
                'orthography':'2010', 'regions':['castellano','voseo','formal'],
                'evidence':'corpus/production/highest-frequency/difficult-source-tables.json#'+lemma,
                'lexical_evidence':'corpus/production/highest-frequency/difficult-source-evidence.json#'+lemma,
                'lexical_line_sha256':evidence[lemma]['lineSha256'],
                'additional_primary_references':PRIMARY,
                'lexical_decisions':'Locally authored scoped learner glosses by configured Sol medium worker; generation only, independent Terra low review required.',
                'inferences':[{'scope':'English grammatical glosses', 'method':'Map attested learner sense into tense/subject-specific English. Modal and be agreement are explicit; no blind regular-template substitution.', 'review_required':True}],
            },
        }
        if lemma in ('ser','estar'):
            record['senses'].append({'id':'impersonal-time' if lemma=='ser' else 'impersonal-weather',
                'meaning':'to be late (impersonal chronological time)' if lemma=='ser' else 'to be cloudy (impersonal weather)'})
            record['usage_restrictions'] = [
                ('Ser commonly expresses identity, classification, characteristics and event time/location; estar commonly locates an entity or presents a condition in a situation or as the result of change. Both verbs can predicate states or properties; the predicate, intended meaning and context determine the choice. This is not a permanent/temporary rule.'),
                'In personal cells the open predicate … is supplied by context. Passive ser and result-state estar require an agreeing Spanish participle; haber perfect participles remain invariant. Personal cells conjugate the head verb; subjectless cells display the selected chronological or weather predicate explicitly.',
            ]
            if lemma=='estar':
                record['provenance']['additional_primary_references'] = {
                    **PRIMARY, 'estar-commands': {'url':'https://www.rae.es/dpd/estar', 'section':'DPD estar(se) 1–2', 'accessed':'2026-11-21'},
                }
                record['provenance']['inferences'].append({'scope':'affirmative tú/vos command realization', 'method':'DPD estar(se) 1 attests estate and requires the second-person singular imperative to be pronominal. Apply the same rule to source tú/vos está, attaching te and applying ordinary enclitic spelling; the vos realization is an explicit grammatical inference, not a separately quoted example.', 'review_required':True})
                record['usage_restrictions'].append('DPD estar(se) 1 requires the affirmative second-person singular imperative to be pronominal (estate). These tú/vos cells therefore show the required pronominal command construction, explicitly overriding the bare source está; they do not extend other estarse senses through the paradigm. Manual NGLE 42.2.2e supports plural nonpronominal commands and describes singular use as rare; the formal usted exhortative is marked accordingly. Negative commands use subjunctive forms (Manual 42.2.1c), so the affirmative tú/vos restriction is not generalized to them. Commands require a context in which the addressee can control the requested behavior.')
        elif lemma=='poder':
            record['senses'].append({'id':'impersonal-possibility', 'meaning':'to be possible (before a subjectless infinitive, exemplified by impersonal haber)'})
            record['usage_restrictions'] = [
                'Normally followed by an infinitive. Ability glosses are representative; permission and epistemic possibility require context-specific can/may/could/might. The conditional need not describe past time.',
                'Preterite ability is bounded and may imply successful performance in affirmative contexts; imperfect describes background or habitual ability. Negated preterite can express inability or refusal. These implications are context-sensitive, not fixed extra senses in every cell.',
            ]
        else:
            record['usage_restrictions'] = [
                'Personal simple forms below are the perfect auxiliary, with an open past participle; they do not express ordinary possession (tener).',
                'Existential haber is subjectless and remains third-person singular in standard Spanish even before plural nouns: hay personas, había personas, ha habido personas. English there is/are and has/have agree with the noun phrase.',
                'Haber de + infinitive expresses formal or dated obligation; haber que + infinitive is impersonal necessity. These meanings are retained as usage notes rather than silently replacing the auxiliary gloss.',
                'The dictionary also labels possessive haber obsolete. No personal compound or imperative applicability is inferred solely from that obsolete sense.',
            ]
        pending = {}
        if lemma=='haber':
            pending['personal-compound-applicability'] = {
                'question':'Which personal compound forms of haber have an attested sense within the learner table?',
                'reason':'Source he habido etc. cannot be glossed as ordinary perfect-auxiliary self-compounding. The obsolete possessive dictionary sense does not establish modern personal compound uses. Universidad de Piura accepts han habido de in an explicit obligation context, while published primary linguistic research describes auxiliary compounds of haber de as marked and points to NGLE 28.6q. This is a real scope/acceptability dispute.',
                'recommendation':'Keep personal compound uses pending until a targeted reviewer establishes an accepted construction or the maintainer selects historical/archaic possessive scope. Do not fill them with ordinary English I have had. Subjectless ha habido etc. are separately supported by existential use.',
                'affected_use_ids':[],
            }
        for use in requirements['build']['requiredUses']:
            uid = use['useId']; category = use['categoryId'].split(':')[-1]; subject = use.get('subjectId','').split(':')[-1]
            key = None
            if not subject and category not in NONFINITE:
                if lemma=='haber':
                    variants = ['hay'] if category=='present' else forms[category]['el']
                    record['overrides'][uid] = {'forms':variants,'glosses':existential_gloss(category)}
                    continue
                complement = {'ser':'late (impersonal chronological time)',
                              'estar':'cloudy (impersonal weather)',
                              'poder':'possible for there to be … (poder before impersonal haber)'}[lemma]
                spanish_complement = {'ser':'tarde', 'estar':'nublado', 'poder':'haber …'}[lemma]
                record['overrides'][uid] = {'forms':[f'{head} {spanish_complement}' for head in forms[category]['el']],
                    'glosses':be_gloss(category,'el',{**labels,'el':'it'},complement)}
                continue
            elif lemma=='estar' and category=='affirmative-command' and subject in ('tu','vos'):
                record['overrides'][uid] = {'forms':['estate'], 'glosses':['stay/be …! (required pronominal command construction; a controlled state or location)']}
                continue
            elif category in ('affirmative-command','negative-command') and lemma in ('poder','haber'):
                explanation = ('The modal ability/permission/possibility sense of poder does not form ordinary direct commands. Its morphological imperative paradigm does not license an instruction to be able to do something; nonmodal lexical uses and rhetorical wishes require a separate scope.' if lemma=='poder' else 'Modern auxiliary and existential haber have no imperative. Historical possessive commands are outside this modern sense scope; their singular is habe, not the conjugator’s he. Exhortative subjunctive clauses are not direct auxiliary commands.')
                record['overrides'][uid] = {'kind':'absence','explanation':explanation}
                continue
            elif subject and category in COMPOUNDS and lemma=='haber':
                key='personal-compound-applicability'
            if key:
                pending[key]['affected_use_ids'].append(uid)
                record['overrides'][uid] = {'kind':'unresolved','explanation':key+': '+pending[key]['question']}
                continue
            if category in NONFINITE:
                values = {
                    'ser':['to be …','being …','been …','to have been …','having been …'],
                    'estar':['to be … (in a state or location)','being … (in a state or location)','been … (in a state or location)','to have been … (in a state or location)','having been … (in a state or location)'],
                    'poder':['to be able to …','being able to …','been able to …','to have been able to …','having been able to …'],
                    'haber':['to have … (perfect auxiliary, followed by a past participle); to exist (existential)','having … (perfect auxiliary, followed by a past participle); existing (existential)','existed (existential participle, used in ha habido etc.)','to have existed; for there to have been … (existential)','having existed; there having been … (existential)'],
                }
                record['gloss_overrides'][uid] = [values[lemma][NONFINITE.index(category)]]
            elif lemma in ('ser','estar'):
                record['gloss_overrides'][uid] = be_gloss(category,subject,labels)
                if lemma=='estar' and category=='affirmative-command' and subject=='usted':
                    record['gloss_overrides'][uid] = [g+' (formal singular exhortative; nonpronominal singular estar is rare)' for g in record['gloss_overrides'][uid]]
            elif lemma=='poder':
                record['gloss_overrides'][uid] = poder_gloss(category,subject,labels)
            else:
                record['gloss_overrides'][uid] = haber_gloss(category,subject,labels)
        record['unresolved'] = [dict(id=k,**v) for k,v in pending.items()]
        record['status'] = 'ready_for_independent_review' if not pending else 'incomplete_pending_targeted_review'
        record['provenance']['inferences'].append({
            'scope':'subjectless uses and scoped command applicability',
            'method':'Apply additional primary construction evidence to the source-attested third-singular paradigm; ser chronological late, estar weather cloudy, poder modal possibility before impersonal haber. Absence is restricted to modern modal/auxiliary command senses, supported by RAE grammatical descriptions.',
            'review_required':True,
        })
        if lemma!='haber':
            record['provenance']['inferences'].append({
                'scope':'explicit subjectless construction realization',
                'method':'Attach the selected construction complement to each source-attested third-singular head form: ser + tarde, estar + nublado (NGLE 41.6p–q), or poder + haber … (DPD haber 4). The open existential complement after haber is shown as an ellipsis in both Spanish and English. Generalizing the construction across rare and compound tenses is grammatical inference, not a claim of separate attestation for every cell. Personal head forms and original source tables remain unchanged.',
                'review_required':True,
            })
        records.append(record)
    return records


def main():
    requirements = read(ROOT/'corpus/requirements.json')
    rules = read(ROOT/'corpus/production/rules.json')
    templates = read(ROOT/'corpus/production/templates.json')
    records = generate_records()
    summaries = []
    for record in records:
        lemma=record['lemma']
        result=expand_production_entry(record,requirements,rules,templates)
        expected_pending={uid for q in record['unresolved'] for uid in q['affected_use_ids']}
        expanded={cell['useId'] for cell in result['candidate']['detail']['cells']}
        required={use['useId'] for use in requirements['build']['requiredUses']}
        assert expanded.isdisjoint(expected_pending)
        assert expanded | expected_pending == required
        assert len(result['unresolved'])==len(expected_pending)
        atomic_write(DEST/f'difficult-{lemma}-record.json',record)
        atomic_write(DEST/f'difficult-{lemma}-candidate.json',result['candidate'])
        summaries.append({'lemma':lemma,'entry_id':record['entry_id'],
                          'required_uses':len(required), 'expanded_uses':len(expanded),
                          'pending_uses':len(expected_pending), 'unresolved_questions':record['unresolved'],
                          'candidateHash':fingerprint(result['candidate']),
                          'inputUnits':input_units(record,rules,templates,requirements),
                          'independent_review':'required; no approval generated'})
    atomic_write(DEST/'difficult-generation.json',{
        'worker':WORKER,'status':'partial_semantic_generation_pending_targeted_evidence_and_independent_review',
        'source_tables_sha256':hashlib.sha256((DEST/'difficult-source-tables.json').read_bytes()).hexdigest(),
        'source_evidence_sha256':hashlib.sha256((DEST/'difficult-source-evidence.json').read_bytes()).hexdigest(),
        'records':summaries, 'shared_lexicon_modified':False, 'approvals_generated':False,
    })
    print([{k:s[k] for k in ('lemma','required_uses','expanded_uses','pending_uses')} for s in summaries])


if __name__=='__main__':
    main()
