"""Coverage declared independently of generated forms, including rare categories."""
from functools import lru_cache
from .common import fingerprint

FINITE = [
    ('present', 'Present indicative'), ('preterite', 'Preterite indicative'),
    ('imperfect', 'Imperfect indicative'), ('future', 'Future indicative'),
    ('conditional', 'Conditional'), ('present-perfect', 'Present perfect indicative'),
    ('pluperfect', 'Pluperfect indicative'), ('future-perfect', 'Future perfect indicative'),
    ('conditional-perfect', 'Conditional perfect'), ('preterite-anterior', 'Preterite anterior (rare)'),
    ('present-subjunctive', 'Present subjunctive'), ('imperfect-subjunctive', 'Imperfect subjunctive'),
    ('present-perfect-subjunctive', 'Present perfect subjunctive'),
    ('pluperfect-subjunctive', 'Pluperfect subjunctive'),
    ('future-subjunctive', 'Future subjunctive (rare)'),
    ('future-perfect-subjunctive', 'Future perfect subjunctive (rare)'),
]
COMMANDS = [('affirmative-command', 'Affirmative commands'), ('negative-command', 'Negative commands')]
NONFINITE = [('infinitive', 'Infinitive'), ('gerund', 'Gerund'), ('participle', 'Participle'),
             ('compound-infinitive', 'Compound infinitive'), ('compound-gerund', 'Compound gerund')]
RARE = {'preterite-anterior', 'future-subjunctive', 'future-perfect-subjunctive'}
COMMON = {'present', 'preterite', 'imperfect', 'affirmative-command', 'negative-command', 'infinitive', 'gerund', 'participle'}
SUBJECTS = [('yo', 'yo'), ('tu', 'tú'), ('vos', 'vos'), ('el', 'él / ella'), ('usted', 'usted'),
            ('nosotros', 'nosotros / nosotras'), ('vosotros', 'vosotros / vosotras'),
            ('ellos', 'ellos / ellas'), ('ustedes', 'ustedes')]


def build_definition():
    categories = FINITE + COMMANDS + NONFINITE
    uses = []
    for category, _ in FINITE + COMMANDS:
        for profile in ['european', 'latin-american']:
            subjects = ['yo', 'tu' if profile == 'european' else 'vos', 'el', 'usted', 'nosotros']
            if profile == 'european':
                subjects.append('vosotros')
            subjects += ['ellos', 'ustedes']
            if category in {c for c, _ in COMMANDS}:
                subjects = [s for s in subjects if s not in ['yo', 'el', 'ellos']]
            for subject in subjects:
                uses.append({'useId': f'es:use-{len(uses)+1:03d}', 'categoryId': f'es:{category}',
                             'profileId': f'es:{profile}', 'subjectId': f'es:{subject}'})
    for category, _ in NONFINITE:
        uses.append({'useId': f'es:use-{len(uses)+1:03d}', 'categoryId': f'es:{category}'})
    # Impersonal finite uses must not be attached to él/ella or usted.
    # Append to retain IDs already assigned to personal and nonfinite uses.
    for category, _ in FINITE:
        uses.append({'useId': f'es:use-{len(uses)+1:03d}', 'categoryId': f'es:{category}'})
    common = [f'es:{c}' for c, _ in categories if c in COMMON]
    return {'schemaVersion': 1, 'contentVersion': 'corpus-1', 'targetLanguage': 'es', 'fixture': False,
            'categories': [{'id': f'es:{c}', 'headingKey': c} for c, _ in categories],
            'subjects': [{'id': f'es:{s}', 'label': label} for s, label in SUBJECTS],
            'profiles': [{'id': 'es:european', 'headingKey': 'european'},
                         {'id': 'es:latin-american', 'headingKey': 'latinAmerican'}],
            'requiredUses': uses, 'presets': [{'id': 'es:common', 'categoryIds': common},
                {'id': 'es:all', 'categoryIds': [f'es:{c}' for c, _ in categories if c not in RARE]}],
            'availableUserLanguages': ['en'],
            'defaults': {'profileId': 'es:european', 'categoryIds': common, 'userLanguage': 'en'}}


def english_text():
    # UI wording needed by the existing app plus the complete grammatical headings.
    return dict(title='Verb Reference', search='Search Spanish verbs', empty='No matching verbs',
                loading='Loading…', loadError='Could not load this entry. Try again.',
                european='European Spanish', latinAmerican='Latin American Spanish',
                noCategories='No categories selected',
                preferencesReset='Settings could not be read and were reset.',
                languageReset='Your saved language is unavailable. English is now selected.',
                saveFailed='Settings apply for this session but may not survive relaunch.',
                **{c: label for c, label in FINITE + COMMANDS + NONFINITE})


def requirements():
    return {'version': 'es-coverage-1', 'build': build_definition(), 'policy':
        'Review eligibility and all required uses. European tú/vosotros; Latin American Rioplatense vos '
        '(hablás/comés/vivís, hablá/comé/viví, present subjunctive hables/comas/vivas), ustedes plural. '
        'Usted/ustedes have third-person agreement and second-person address glosses. '
        'Include accepted -ra/-se and other complete alternatives, correct clitic placement/accents for pronominals, '
        'haber compounds and simple/compound nonfinite forms, rare categories, commands. '
        'Exclude estar+gerund and ir+a+infinitive periphrases. Do not fabricate defective/impersonal uses: '
        'explicit absence must have an English explanation. Missing data is never absence. '
        'Subjectless finite cells cover genuine impersonal uses, independently of personal él/ella/usted cells. '
        'Do not attach an impersonal weather gloss to a personal subject. Mark an inapplicable impersonal use '
        'absent with an explanation; do not invent impersonal meanings or add se-passive/periphrastic tables. '
        'English grammatical gloss alternatives preserve every subject meaning; wording need not be identical. '
        'Source annotation/shape does not prove eligibility. A nonverb or invalid lemma must fail eligibility. '
        'Every listed use must be addressed, including absences; do not silently reduce coverage.'}


@lru_cache(maxsize=1)
def requirements_hash():
    return fingerprint(requirements())


def cell_id(entry_id, use_id):
    return f"{entry_id}-cell-{use_id.split('-')[-1]}"


def context(entry, use):
    return {'entry': {'id': entry['id'], 'lemma': entry['lemma']}, 'use': use,
            'requirements': requirements_hash()}
