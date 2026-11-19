"""Evaluator-only authoring script. Do not put this file in generator contexts.

Authored from primary grammatical references, not from candidate tables or
generator records. It builds a saved reference, never runs during scoring.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def six(text):
    return [item.split('/') for item in text.split()]


# The rows are independently transcribed regular endings; slash joins complete
# alternatives in one cell, never a combined displayed string.
ROWS = {
    'ar': {
        'present': 'o as a amos áis an', 'preterite': 'é aste ó amos asteis aron',
        'imperfect': 'aba abas aba ábamos abais aban',
        'present-subjunctive': 'e es e emos éis en',
        'imperfect-subjunctive': 'ara/ase aras/ases ara/ase áramos/ásemos arais/aseis aran/asen',
        'future-subjunctive': 'are ares are áremos areis aren'},
    'er': {
        'present': 'o es e emos éis en', 'preterite': 'í iste ió imos isteis ieron',
        'imperfect': 'ía ías ía íamos íais ían',
        'present-subjunctive': 'a as a amos áis an',
        'imperfect-subjunctive': 'iera/iese ieras/ieses iera/iese iéramos/iésemos ierais/ieseis ieran/iesen',
        'future-subjunctive': 'iere ieres iere iéremos iereis ieren'},
    'ir': {
        'present': 'o es e imos ís en', 'preterite': 'í iste ió imos isteis ieron',
        'imperfect': 'ía ías ía íamos íais ían',
        'present-subjunctive': 'a as a amos áis an',
        'imperfect-subjunctive': 'iera/iese ieras/ieses iera/iese iéramos/iésemos ierais/ieseis ieran/iesen',
        'future-subjunctive': 'iere ieres iere iéremos iereis ieren'}}
AUX = {
    'present-perfect': 'he has ha hemos habéis han',
    'pluperfect': 'había habías había habíamos habíais habían',
    'preterite-anterior': 'hube hubiste hubo hubimos hubisteis hubieron',
    'future-perfect': 'habré habrás habrá habremos habréis habrán',
    'conditional-perfect': 'habría habrías habría habríamos habríais habrían',
    'present-perfect-subjunctive': 'haya hayas haya hayamos hayáis hayan',
    'pluperfect-subjunctive': 'hubiera/hubiese hubieras/hubieses hubiera/hubiese hubiéramos/hubiésemos hubierais/hubieseis hubieran/hubiesen',
    'future-perfect-subjunctive': 'hubiere hubieres hubiere hubiéremos hubiereis hubieren'}
PERSON = {'yo': 0, 'tu': 1, 'vos': 1, 'el': 2, 'usted': 2, 'nosotros': 3, 'vosotros': 4, 'ellos': 5, 'ustedes': 5}
PARTICIPLES = dict(zip(
    'ser arrepentirse llover hablar comer vivir tener estar poder hacer haber decir dar ir ver querer seguir saber poner conocer dormir pedir jugar buscar leer'.split(),
    'sido arrepentido llovido hablado comido vivido tenido estado podido hecho habido dicho dado ido visto querido seguido sabido puesto conocido dormido pedido jugado buscado leído'.split()))


def regular(lemma, use):
    group, stem = lemma[-2:], lemma[:-2]
    category = use['categoryId'].removeprefix('es:')
    subject = use.get('subjectId', '').removeprefix('es:')
    part = stem + ('ado' if group == 'ar' else 'ido')
    if not subject and category not in ('infinitive', 'gerund', 'participle', 'compound-infinitive', 'compound-gerund'):
        return None
    nonfinite = {'infinitive': lemma, 'gerund': stem + ('ando' if group == 'ar' else 'iendo'),
                 'participle': part, 'compound-infinitive': 'haber ' + part, 'compound-gerund': 'habiendo ' + part}
    if category in nonfinite:
        return [nonfinite[category]]
    person = PERSON[subject]
    if category in AUX:
        return [aux + ' ' + part for aux in six(AUX[category])[person]]
    if category in ('future', 'conditional'):
        endings = 'é ás á emos éis án' if category == 'future' else 'ía ías ía íamos íais ían'
        return [lemma + six(endings)[person][0]]
    if category == 'present' and subject == 'vos':
        return [stem + {'ar': 'ás', 'er': 'és', 'ir': 'ís'}[group]]
    if category.endswith('command'):
        subj = [stem + ending for ending in six(ROWS[group]['present-subjunctive'])[person]]
        if category == 'negative-command':
            return ['no ' + form for form in subj]
        if subject == 'tu':
            return [stem + ('a' if group == 'ar' else 'e')]
        if subject == 'vos':
            return [stem + {'ar': 'á', 'er': 'é', 'ir': 'í'}[group]]
        if subject == 'vosotros':
            return [lemma[:-1] + 'd']
        return subj
    return [stem + ending for ending in six(ROWS[group][category])[person]]


def main():
    sample = json.loads((ROOT / 'corpus/benchmark/sample.json').read_text())
    requirements = json.loads((ROOT / 'corpus/requirements.json').read_text())
    uses = requirements['build']['requiredUses']
    entries = []
    bylemma = {}
    for source in sample['entries']:
        lemma = source['lemma']
        # Pilot examples are disclosed; hold out complete lemma identities, never
        # a random selection of overlapping cells from the same verb.
        split = 'heldout' if int(hashlib.sha256(('eval-v1:' + source['id']).encode()).hexdigest(), 16) % 5 == 0 else 'development'
        if lemma in ('ser', 'arrepentirse', 'llover'):
            split = 'disclosed-pilot'
        entry = {'entryId': source['id'], 'lemma': lemma, 'cohort': source['cohort'], 'stratum': source['stratum'],
                 'split': split, 'cases': [], 'unresolved': []}
        def add(use, **fields):
            entry['cases'].append({'id': source['id'] + ':' + use['useId'].removeprefix('es:'), 'useId': use['useId'],
                                   'sources': ['rae-models'], **fields})
        # Identity comes from the independently pinned primary CORPES inventory;
        # it does not establish lexical eligibility (notably anser).
        add(next(u for u in uses if u['useId'] == 'es:use-259'), alternatives=[lemma], sources=['corpes-identity'])
        if lemma in ('hablar', 'comer', 'vivir'):
            entry['cases'] = []
            for use in uses:
                forms = regular(lemma, use)
                if forms is None:
                    add(use, kind='absence', explanationPatterns=['impersonal|subjectless|subject|not (?:normally )?used'])
                else:
                    add(use, alternatives=forms)
            english = {'hablar': 'speak|talk', 'comer': 'eat', 'vivir': 'live'}[lemma]
            for case in entry['cases']:
                if case['useId'] == 'es:use-259':
                    case['glossPatterns'] = [english]
                    case['sources'].append('dle-' + lemma)
                if case['useId'] == 'es:use-001':
                    case['glossPatterns'] = [r'\bI\b', english]
                    case['sources'].append('dle-' + lemma)
            # Full form paradigms are curated; broad gloss correctness and all
            # lexical restrictions are separate unresolved review obligations.
            entry['unresolved'].append('Independent review of English tense/address gloss templates remains unavailable.')
        else:
            part = PARTICIPLES.get(lemma)
            if part:
                add(next(u for u in uses if u['useId'] == 'es:use-261'), alternatives=[part])
            entry['unresolved'].append('Full independent lexical sense, eligibility, alternatives and restriction review is not complete.')
        if lemma not in ('hablar', 'comer', 'vivir'):
            entry['unresolved'].append('No independently verified English gloss reference for this entry in this freeze.')
        if lemma == 'anser':
            entry['unresolved'].append('CORPES lemma identity alone does not establish that anser is an eligible Spanish verb.')
        entries.append(entry)
        bylemma[lemma] = entry
    def case(lemma, use_id, **fields):
        entry = bylemma[lemma]
        entry['cases'].append({'id': entry['entryId'] + ':' + use_id.removeprefix('es:'), 'useId': use_id,
                                'sources': ['rae-models'], **fields})
    case('arrepentirse', 'es:use-001', alternatives=['me arrepiento'])
    case('arrepentirse', 'es:use-241', alternatives=['arrepiéntete'])
    case('arrepentirse', 'es:use-246', alternatives=['arrepentite'])
    case('arrepentirse', 'es:use-250', alternatives=['no te arrepientas'])
    case('arrepentirse', 'es:use-260', alternatives=['arrepintiéndose'])
    case('ser', 'es:use-001', alternatives=['soy'])
    case('ser', 'es:use-010', alternatives=['sos'])
    case('ser', 'es:use-016', alternatives=['fui'])
    case('ser', 'es:use-170', alternatives=['fuéramos', 'fuésemos'])
    case('llover', 'es:use-264', alternatives=['llueve'], glossPatterns=[r'\bit\b', 'rain'], sources=['rae-llover'])
    # RAE licenses personal figurative uses; blanket absence is not a valid key.
    # This prohibits an unqualified literal weather gloss without claiming that
    # every conceivable personal literary use is impossible.
    case('llover', 'es:use-002', forbiddenGlossPatterns=[r'^\s*you rain[.!]?\s*$'], sources=['rae-llover'])
    case('leer', 'es:use-018', alternatives=['leyó'])
    case('dormir', 'es:use-018', alternatives=['durmió'])
    case('pedir', 'es:use-018', alternatives=['pidió'])
    case('jugar', 'es:use-001', alternatives=['juego'])
    case('hacer', 'es:use-241', alternatives=['haz'])
    def target(lemma, use_id):
        return {'entryId': bylemma[lemma]['entryId'], 'useId': use_id}
    key = {'schemaVersion': 1, 'frozen': True, 'sampleSha256': sha(sample),
           'disclosedPilotLemmas': ['ser', 'arrepentirse', 'llover'],
           'splitMethod': 'sha256(eval-v1:entryId) mod 5 = 0; pilot lemmas disclosed separately',
           'entries': entries, 'faultTargets': {
               'incorrect-participle': [target('hacer', 'es:use-261')],
               'missing-vos-form': [target('hablar', 'es:use-010')],
               'erroneous-shared-tense-rule': [target(lemma, 'es:use-136') for lemma in ('hablar', 'comer', 'vivir')],
               'mistranslated-gloss': [target('hablar', 'es:use-001')],
               'false-personal-use': [target('llover', 'es:use-002')]}}
    path = HERE / 'reference-key.json'
    if path.exists():
        raise SystemExit('Refusing to overwrite existing frozen reference; create a versioned adjudicated freeze.')
    path.write_bytes(canonical(key))
    manifest = {'schemaVersion': 1, 'keySha256': sha(key), 'sampleSha256': sha(sample),
                'entries': len(entries), 'cases': sum(len(e['cases']) for e in entries),
                'fullFormParadigms': 3, 'fullFormParadigmCells': 837,
                'unresolvedEntries': sum(bool(e['unresolved']) for e in entries),
                'heldoutEntries': sum(e['split'] == 'heldout' for e in entries),
                'freezeOrder': 'before first candidate inspection or scoring',
                'createdDate': '2026-11-19', 'referenceStatus': 'partial; cannot authorize scale'}
    (HERE / 'freeze.json').write_bytes(canonical(manifest))


if __name__ == '__main__':
    main()
