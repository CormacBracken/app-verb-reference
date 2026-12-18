"""Deterministic, fail-visible expansion of compact lexical decisions.

No network, model, legacy generator or receipt-validator imports. ``expand_entry``
returns an offline ``detail``/``contents`` envelope plus hashes and a trace for
EVERY required use, including unresolved uses. An unresolved use is omitted from
``detail.cells``: missing knowledge must never be represented as grammatical
absence. Review status is deliberately independent from mechanical expansion.

Lexical contract: entry_id, lemma, paradigm (regular-ar/er/ir), english
(base, third, past, participle, gerund), optional base_lemma, pronominal,
principal_parts, forms[category][subject], overrides[useId], gloss_overrides[useId],
impersonal {kind: absence, explanation: ...}, and restrictions[useId].
Overrides are final surface forms (including clitics); forms are bare forms.
Explicit restriction/override absences require an English explanation. Optional
impersonal {kind: weather, english: {...}} uses third-singular forms and 'it';
llover's personal/figurative cells additionally need explicit scoped overrides or
personal_usage {kind: figurative, explanation: ...}, never weather glosses.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any


from tooling.corpus.common import fingerprint


def _list(value: Any) -> list[str]:
    return [value] if isinstance(value, str) else list(value)


def _plain(text: str) -> str:
    return text.translate(str.maketrans('áéíóú', 'aeiou'))


def _vowel_nuclei(text: str) -> list[list[int]]:
    vowels = 'aeiouáéíóúü'
    strong = 'aeoáéóíú'
    nuclei: list[list[int]] = []
    for index, char in enumerate(text):
        if char not in vowels:
            continue
        if nuclei and index == nuclei[-1][-1] + 1:
            last = text[nuclei[-1][-1]]
            if not (char in strong and last in strong):
                nuclei[-1].append(index)
                continue
        nuclei.append([index])
    return nuclei


def _attach(form: str, clitic: str, subject: str, category: str) -> str:
    """Attach one reflexive clitic for the supported regular/principal patterns.

    The accented nucleus remains the original stressed nucleus. Contiguous
    vowels form a nucleus unless both are strong or an accented weak vowel
    forces hiatus. Ambiguous imported forms should supply final overrides.
    """
    if category == 'infinitive':
        return form + clitic
    if category == 'affirmative-command' and subject == 'vosotros':
        if not form.endswith('d'):
            raise ValueError('vosotros clitic attachment needs explicit override')
        base = form[:-1]
        if base.endswith('i'):
            base = base[:-1] + 'í'
        return base + clitic
    nuclei = _vowel_nuclei(form)
    if not nuclei:
        raise ValueError('clitic attachment needs a vowel nucleus')
    accented = next((i for i,c in enumerate(form) if c in 'áéíóú'), None)
    if accented is None:
        nucleus = nuclei[-2 if _plain(form[-1]) in 'aeiouns' and len(nuclei)>1 else -1]
        accented = next((i for i in nucleus if form[i] in 'aeo'), nucleus[0])
    base = form[:-1] if category == 'affirmative-command' and subject == 'nosotros' and form.endswith('s') else form
    combined = _plain(base) + clitic
    # Find default stress after attachment with the same nucleus algorithm.
    combined_nuclei = _vowel_nuclei(combined)
    default = combined_nuclei[-2 if combined[-1] in 'aeiouns' and len(combined_nuclei)>1 else -1]
    if accented not in default:
        chars = list(combined)
        chars[accented] = dict(zip('aeiou', 'áéíóú'))[chars[accented]]
        return ''.join(chars)
    # Preserve weak-vowel hiatus in explicitly accented source forms.
    if form[accented] in 'íú' and any(abs(accented-j)==1 for n in nuclei for j in n if j != accented):
        chars = list(combined)
        chars[accented] = form[accented]
        return ''.join(chars)
    return combined


def _bare(record: dict, category: str, subject: str, rules: dict) -> tuple[list[str], list[str]]:
    """Return bare forms and exact shared/lexical paths used."""
    agreement = rules['subject_agreement'].get(subject, subject)
    supplied = record.get('forms', {}).get(category, {})
    if isinstance(supplied, dict) and (subject in supplied or agreement in supplied):
        key = subject if subject in supplied else agreement
        return _list(supplied[key]), [f'lexical.forms.{category}.{key}']
    if isinstance(supplied, list):
        return supplied, [f'lexical.forms.{category}']
    base = record.get('base_lemma') or (record['lemma'][:-2] if record.get('pronominal') else record['lemma'])
    paradigm = record.get('paradigm')
    model = rules.get('regular', {}).get(paradigm)
    stem = base[:-2]
    parts = record.get('principal_parts', {})
    if category == 'infinitive':
        return [base], ['lexical.base_lemma']
    if category in ('gerund', 'participle'):
        if parts.get(category):
            return _list(parts[category]), [f'lexical.principal_parts.{category}']
        if not model:
            raise ValueError(f'no {category} principal part or supported paradigm')
        return [stem + model[category]], [f'rules.regular.{paradigm}.{category}']
    if category in rules['haber'] or category in ('compound-infinitive','compound-gerund'):
        participles, paths = _bare(record, 'participle', subject, rules)
        if category == 'compound-infinitive':
            auxiliaries = [rules['nonfinite_auxiliaries'][category]]
        elif category == 'compound-gerund':
            auxiliaries = [rules['nonfinite_auxiliaries'][category]]
        else:
            index = rules['subjects'].index(agreement)
            auxiliaries = _list(rules['haber'][category][index])
        return [a+' '+p for a in auxiliaries for p in participles], paths + [f'rules.haber.{category}' if category in rules['haber'] else f'rules.nonfinite_auxiliaries.{category}']
    if not model:
        raise ValueError('unsupported or unresolved paradigm')
    if not base.endswith(paradigm[-2:]):
        raise ValueError('paradigm ending disagrees with base lemma')
    if category == 'affirmative-command':
        return [stem + model[category][subject]], [f'rules.regular.{paradigm}.{category}.{subject}']
    if category == 'negative-command':
        forms, paths = _bare(record, 'present-subjunctive', subject, rules)
        return ['no '+f for f in forms], paths + ['rules.negative-command']
    index = rules['subjects'].index(agreement)
    if category in ('future','conditional'):
        future_stem = parts.get('future_stem', base)
        return [future_stem + rules[category][index]], [f'rules.{category}', 'lexical.principal_parts.future_stem']
    if category not in model:
        raise ValueError(f'unsupported category {category}')
    return [stem + e for e in _list(model[category][index])], [f'rules.regular.{paradigm}.{category}']


def _surface(record: dict, category: str, subject: str, rules: dict) -> tuple[list[str], list[str]]:
    forms, paths = _bare(record, category, subject, rules)
    if not record.get('pronominal') or category == 'participle':
        return forms, paths
    clitic = rules['clitics'].get(subject, 'se')
    if category in ('compound-infinitive','compound-gerund'):
        mode = 'infinitive' if category == 'compound-infinitive' else 'gerund'
        forms = [_attach(f.split(' ',1)[0],clitic,subject,mode)+' '+f.split(' ',1)[1] for f in forms]
    elif category in ('infinitive','gerund','affirmative-command'):
        forms = [_attach(f, clitic, subject, category) for f in forms]
    elif category == 'negative-command':
        forms = ['no '+clitic+' '+f[3:] for f in forms]
    else:
        forms = [clitic+' '+f for f in forms]
    return forms, paths + ['rules.clitics', 'rules.clitic-accentuation']


def _glosses(english: dict, category: str, subject: str, templates: dict, weather: bool=False) -> list[str]:
    needed = ('base','third','past','participle','gerund')
    if not isinstance(english, dict) or any(not english.get(k) for k in needed):
        raise ValueError('English lexical forms incomplete')
    third = subject == 'el' or weather
    context = dict(english)
    context.update(subject='it' if weather else templates['subjects'].get(subject,''),
                   present=english['third'] if third else english['base'],
                   have='has' if third else 'have',
                   was='was' if subject in ('yo','el') or weather else 'were')
    if english['base'] == 'be' or english['base'].startswith('be '):
        suffix = english['base'][2:]
        context['present'] = ('is' if third else 'am' if subject == 'yo' else 'are') + suffix
        context['past'] = context['was'] + suffix
    elif english['base'].startswith('not ') and not third:
        context['present'] = 'do ' + english['base']
    if category == 'negative-command' and english['base'].startswith('not '):
        context['base'] = 'fail to ' + english['base'][4:]
    if subject or weather:
        reflexive, possessive = {
            'yo': ('myself', 'my'), 'el': ('himself/herself', 'his/her'),
            'nosotros': ('ourselves', 'our'), 'ellos': ('themselves', 'their'),
            'vosotros': ('yourselves', 'your'), 'ustedes': ('yourselves', 'your'),
        }.get(subject, ('yourself', 'your'))
        if weather:
            reflexive, possessive = 'itself', 'its'
        for key in ('base', 'third', 'past', 'participle', 'gerund', 'present'):
            context[key] = context[key].replace('oneself', reflexive).replace("one's", possessive)
    return [t.format(**context) for t in templates['categories'][category]]


def expand_entry(record: dict, requirements: dict, rules: dict, templates: dict) -> dict:
    """Expand all attempted uses; never infer approval or genuine absence."""
    entry_id = record.get('entry_id', record.get('id'))
    if not entry_id:
        raise ValueError('lexical record needs entry_id')
    hashes = {name: fingerprint(value) for name,value in
              [('lexical',record),('requirements',requirements),('rules',rules),('templates',templates)]}
    hashes['expander'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    versions = {name: value.get('version', value.get('schema_version')) for name,value in
                [('lexical',record),('requirements',requirements),('rules',rules),('templates',templates)]}
    cells, contents, traces, unresolved = [], {}, {}, []
    for use in requirements['build']['requiredUses']:
        use_id = use['useId']
        cell_id = entry_id+'-cell-'+use_id.rsplit('-',1)[-1]
        category = use['categoryId'].split(':',1)[-1]
        subject = use.get('subjectId','').split(':',1)[-1]
        trace = {'useId':use_id, 'inputHashes':hashes, 'paths':['lexical', 'requirements.build.requiredUses.'+use_id, 'templates.categories.'+category]}
        traces[cell_id] = trace
        try:
            override = record.get('overrides',{}).get(use_id)
            restriction = record.get('restrictions',{}).get(use_id)
            decision = override if override is not None else restriction
            weather = False
            impersonal = record.get('impersonal', {})
            if not subject and category not in ('infinitive','gerund','participle','compound-infinitive','compound-gerund'):
                if not decision:
                    if isinstance(impersonal, dict) and impersonal.get('kind') == 'absence':
                        decision = impersonal
                    elif isinstance(impersonal, dict) and impersonal.get('kind') == 'weather':
                        weather = True
                    else:
                        raise ValueError('impersonal applicability not resolved')
                trace['paths'].append('lexical.impersonal')
            if record['lemma'] == 'llover' and subject and not decision:
                usage = record.get('personal_usage',{})
                if usage.get('kind') != 'figurative' or not usage.get('explanation'):
                    raise ValueError('llover personal figurative applicability/gloss unresolved')
                trace['paths'].append('lexical.personal_usage')
            if isinstance(decision, dict) and decision.get('kind') == 'unresolved':
                raise ValueError(decision.get('explanation','explicit unresolved restriction'))
            cell = dict(use, id=cell_id)
            if isinstance(decision, dict) and decision.get('kind') == 'absence':
                explanation = decision.get('explanation') or decision.get('absenceExplanation')
                if not explanation:
                    raise ValueError('absence lacks English explanation')
                cell['realization'] = {'kind':'absence'}
                content = {'glosses':[], 'absenceExplanation':explanation}
                trace['paths'].append('lexical.restrictions.'+use_id if restriction else 'lexical.overrides.'+use_id if override else 'lexical.impersonal')
            else:
                if isinstance(decision, (str,list)):
                    forms = _list(decision)
                    paths = ['lexical.overrides.'+use_id]
                elif isinstance(decision, dict) and (decision.get('forms') or decision.get('alternatives')):
                    forms = _list(decision.get('forms') or decision['alternatives'])
                    paths = ['lexical.overrides.'+use_id]
                else:
                    forms, paths = _surface(record,category, 'el' if weather else subject,rules)
                if not forms or not all(isinstance(f,str) and f.strip() for f in forms):
                    raise ValueError('empty form alternatives')
                english = impersonal.get('english',record.get('english',{})) if weather else record.get('english',{})
                gloss_override = record.get('gloss_overrides',{}).get(use_id)
                if isinstance(decision, dict):
                    gloss_override = decision.get('glosses',gloss_override)
                glosses = _list(gloss_override) if gloss_override else _glosses(english, category,subject,templates,weather)
                if not glosses or not all(isinstance(g,str) and g.strip() for g in glosses):
                    raise ValueError('empty gloss alternatives')
                cell['realization'] = {'kind':'forms','alternatives':list(dict.fromkeys(forms))}
                content = {'glosses':list(dict.fromkeys(glosses))}
                trace['paths'].extend(paths)
                trace['paths'].append('lexical.gloss_overrides.'+use_id if gloss_override else 'lexical.english')
            cells.append(cell)
            contents[cell_id] = content
            trace['status'] = 'expanded'
            trace['outputHash'] = fingerprint({'cell':cell,'content':content})
        except (ValueError,KeyError,TypeError,IndexError) as exc:
            reason = f'{use_id}: {exc}'
            unresolved.append(reason)
            trace.update(status='unresolved',reason=str(exc))
    return {'candidate':{'detail':{'entryId':entry_id,'schemaVersion':1,'cells':cells},
                         'contents':[{'entryId':entry_id,'schemaVersion':1,'userLanguage':'en','cells':contents}]},
            'dependencies':{'inputHashes':hashes,'inputVersions':versions,'cells':traces},
            'unresolved':unresolved}
