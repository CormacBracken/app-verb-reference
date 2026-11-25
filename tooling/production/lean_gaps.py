"""Generate inferred forms for lean source gaps.

The pinned Kaikki archive supplies explicit cells and independent coverage
checks. Generated records retain their inference kind, while explicit archive
cells overlaid onto those records keep their own source provenance. Raw
inference coverage and post-overlay source consistency are measured separately.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import re

from tooling.benchmark.expand import _attach
from tooling.corpus.common import fingerprint, read, require, write
from tooling.production import lean_forms, wiki_forms

ROOT = Path(__file__).resolve().parents[2]
GAP_FORMS = ROOT / 'corpus/lean/gap-forms.json'
VERSION = 'lean-gap-forms-1'
FORM_ONLY_VERSION = 'lean-source-forms-1'
SOURCE_ID = 'kaikki-Spanish-local'
MIN_REFERENCE_SUPPORTED_RATE = 0.95
SUPPORTED_KINDS = (
    'prefix_inference',
    'irregular_family_inference',
    'regular_fallback_inference',
)
PREFIXES = (
    'contra', 'sobre', 'super', 'trans', 'entre', 'inter', 'intra', 'extra',
    'circun', 'cuasi', 'bien', 'male', 'anti', 'auto', 'multi', 'mono',
    'post', 'tras', 'pre', 'des', 'con', 'sub', 'sin', 'mal', 'ben', 'co',
    're', 'en', 'em', 'in', 'im', 'pro', 'a',
)
WEAK_PREFIXES = frozenset({'a', 'co', 'em', 'en', 'im', 'in'})
FAMILIES = (
    ('ducir', 'conducir', 'prefix'),
    ('decir', 'decir', 'prefix'),
    ('hacer', 'hacer', 'prefix'),
    ('poner', 'poner', 'prefix'),
    ('tener', 'tener', 'prefix'),
    ('venir', 'venir', 'prefix'),
    ('salir', 'salir', 'prefix'),
    ('valer', 'valer', 'prefix'),
    ('caber', 'caber', 'prefix'),
    ('saber', 'saber', 'prefix'),
    ('querer', 'querer', 'prefix'),
    ('poder', 'poder', 'prefix'),
    ('dormir', 'dormir', 'prefix'),
    ('morir', 'morir', 'prefix'),
    ('sentir', 'sentir', 'prefix'),
    ('pedir', 'pedir', 'prefix'),
    ('servir', 'servir', 'prefix'),
    ('seguir', 'seguir', 'prefix'),
    ('repetir', 'repetir', 'prefix'),
    ('vestir', 'vestir', 'prefix'),
    ('medir', 'medir', 'prefix'),
    ('elegir', 'elegir', 'prefix'),
    ('corregir', 'corregir', 'prefix'),
    ('coger', 'coger', 'prefix'),
    ('mover', 'mover', 'prefix'),
    ('volver', 'volver', 'prefix'),
    ('resolver', 'resolver', 'prefix'),
    ('llover', 'llover', 'prefix'),
    ('oler', 'oler', 'prefix'),
    ('cocer', 'cocer', 'prefix'),
    ('nacer', 'nacer', 'prefix'),
    ('conocer', 'conocer', 'prefix'),
    ('parecer', 'parecer', 'prefix'),
    ('crecer', 'crecer', 'prefix'),
    ('agradecer', 'agradecer', 'prefix'),
    ('traer', 'traer', 'prefix'),
    ('caer', 'caer', 'prefix'),
    ('oír', 'oír', 'prefix'),
    ('huir', 'huir', 'prefix'),
    ('reír', 'reír', 'prefix'),
    ('uir', 'construir', 'stem'),
    ('eer', 'leer', 'stem'),
    ('aer', 'caer', 'stem'),
)
FAMILIES = tuple(sorted(FAMILIES, key=lambda item: -len(item[0])))
FINITE = (
    'present', 'preterite', 'imperfect', 'future', 'conditional',
    'present-perfect', 'pluperfect', 'future-perfect', 'conditional-perfect',
    'preterite-anterior', 'present-subjunctive', 'imperfect-subjunctive',
    'present-perfect-subjunctive', 'pluperfect-subjunctive',
    'future-subjunctive', 'future-perfect-subjunctive',
)
COMPOUND = frozenset({
    'present-perfect', 'pluperfect', 'future-perfect', 'conditional-perfect',
    'preterite-anterior', 'present-perfect-subjunctive',
    'pluperfect-subjunctive', 'future-perfect-subjunctive',
})
COMMANDS = (
    ('tu', 'castellano', 1), ('vos', 'voseo', 1), ('usted', 'formal', 1),
    ('nosotros', 'castellano', 3), ('vosotros', 'castellano', 4),
    ('ustedes', 'formal', 4),
)
NONFINITE = ('infinitive', 'gerund', 'participle',
             'compound-infinitive', 'compound-gerund')
CLITICS = {
    'yo': 'me', 'tu': 'te', 'vos': 'te', 'el': 'se', 'usted': 'se',
    'nosotros': 'nos', 'vosotros': 'os', 'ellos': 'se', 'ustedes': 'se',
}


def _variants(values):
    return list(dict.fromkeys(value for value in values
                              if isinstance(value, str) and value.strip() and value != '-'))


def _known_records(root):
    inputs = Path(root) / 'corpus/production'
    records = [record for record in read(inputs / 'lexicon.json')['records']
               if isinstance(record, dict) and isinstance(record.get('forms'), dict)]
    form_only = Path(root) / 'corpus/lean/form-only.json'
    if form_only.is_file():
        records.extend(record for record in read(form_only)['records']
                       if isinstance(record, dict) and isinstance(record.get('forms'), dict))
    by_identity, by_lemma = {}, {}
    for record in records:
        identity, lemma = record.get('entry_id'), record.get('lemma')
        if not isinstance(identity, str) or not isinstance(lemma, str):
            continue
        require(identity not in by_identity, 'Duplicate known gap base identity')
        by_identity[identity] = record
        by_lemma.setdefault(lemma, record)
    return by_identity, by_lemma


def _prefix_basis(lemma, by_lemma):
    pronominal = lemma.endswith('se')
    for prefix in PREFIXES:
        if not lemma.startswith(prefix):
            continue
        base = lemma[len(prefix):]
        minimum = 6 if prefix in WEAK_PREFIXES else 4
        if len(base) < minimum or base.endswith('se') != pronominal:
            continue
        record = by_lemma.get(base)
        if record is not None and record.get('forms'):
            return prefix, base, record
    return None


def _replace_core(value, old, new):
    if value.startswith('no '):
        return 'no ' + _replace_core(value[3:], old, new)
    for clitic in ('me', 'te', 'se', 'nos', 'os'):
        if value.startswith(clitic + ' '):
            return clitic + ' ' + _replace_core(value[len(clitic) + 1:], old, new)
    if ' ' in value:
        auxiliary, core = value.split(' ', 1)
        return auxiliary + ' ' + _replace_core(core, old, new)
    if not old:
        return new + value
    if old and value.startswith(old):
        return new + value[len(old):]
    return value


def _prefix_core(value, prefix):
    if value.startswith('no '):
        return 'no ' + _prefix_core(value[3:], prefix)
    for clitic in ('me', 'te', 'se', 'nos', 'os'):
        if value.startswith(clitic + ' '):
            return clitic + ' ' + _prefix_core(value[len(clitic) + 1:], prefix)
    if ' ' in value:
        auxiliary, core = value.split(' ', 1)
        return auxiliary + ' ' + _prefix_core(core, prefix)
    return prefix + value


def _map_forms(forms, transform):
    mapped = {}
    for category, value in forms.items():
        if isinstance(value, dict):
            mapped[category] = {
                subject: _variants([
                    transform(form) for form in alternatives
                    if isinstance(form, str) and '/' not in form
                ])
                for subject, alternatives in value.items()
            }
            mapped[category] = {subject: alternatives for subject, alternatives in
                                mapped[category].items() if alternatives}
        elif isinstance(value, list):
            alternatives = _variants([
                transform(form) for form in value
                if isinstance(form, str) and '/' not in form
            ])
            if alternatives:
                mapped[category] = alternatives
        if not mapped.get(category):
            mapped.pop(category, None)
    return mapped


def _prefix_forms(record, prefix):
    return _map_forms(record['forms'], lambda value: _prefix_core(value, prefix))


def _family_basis(lemma, by_lemma):
    pronominal = lemma.endswith('se')
    for suffix, model_lemma, mode in FAMILIES:
        if lemma == model_lemma or not lemma.endswith(suffix):
            continue
        if model_lemma.endswith('se') != pronominal:
            continue
        model = by_lemma.get(model_lemma)
        if model is None:
            continue
        if mode == 'stem':
            old, new = model_lemma[:-2], lemma[:-2]
        else:
            old, new = model_lemma[:-len(suffix)], lemma[:-len(suffix)]
        if not new or old == new:
            continue
        mapped = _map_forms(model['forms'], lambda value: _replace_core(value, old, new))
        if mapped != model['forms']:
            return suffix, model_lemma, mode, old, new, model, mapped
    return None


def _orthographic_stem(lemma, stem, ending):
    if not ending:
        return stem
    first = ending[0]
    if lemma.endswith('guar') and first in 'eé':
        return stem[:-2] + 'gü'
    if lemma.endswith('car') and first in 'eé':
        return stem[:-1] + 'qu'
    if lemma.endswith('gar') and first in 'eé':
        return stem[:-1] + 'gu'
    if lemma.endswith('zar') and first in 'eé':
        return stem[:-1] + 'c'
    if lemma.endswith(('ger', 'gir')) and first in 'oa':
        return stem[:-1] + 'j'
    if lemma.endswith(('cer', 'cir')) and first in 'oa':
        return stem[:-1] + 'z'
    if lemma.endswith('guir') and first in 'oa':
        return stem[:-2] + 'g'
    if lemma.endswith('quir') and first in 'oa':
        return stem[:-2] + 'c'
    return stem


def _regular_bare(lemma, category, subject, rules):
    ending = lemma[-2:]
    paradigm = 'regular-' + ending
    model = rules['regular'][paradigm]
    stem = lemma[:-2]
    if category == 'infinitive':
        return [lemma]
    if category in ('gerund', 'participle'):
        return [stem + model[category]]
    agreement = rules['subject_agreement'].get(subject, subject)
    index = rules['subjects'].index(agreement)
    if category == 'affirmative-command':
        return [_orthographic_stem(lemma, stem, model[category][subject]) +
                model[category][subject]]
    if category == 'negative-command':
        return ['no ' + form for form in _regular_bare(
            lemma, 'present-subjunctive', subject, rules)]
    if category in ('future', 'conditional'):
        return [lemma + suffix for suffix in
                (rules[category][index] if isinstance(rules[category][index], list)
                 else [rules[category][index]])]
    endings = model[category][index]
    endings = endings if isinstance(endings, list) else [endings]
    return [_orthographic_stem(lemma, stem, suffix) + suffix for suffix in endings]


def _regular_compound(lemma, category, subject, rules):
    agreement = rules['subject_agreement'].get(subject, subject)
    index = rules['subjects'].index(agreement)
    auxiliaries = rules['haber'][category][index]
    auxiliaries = auxiliaries if isinstance(auxiliaries, list) else [auxiliaries]
    participles = _regular_bare(lemma, 'participle', subject, rules)
    return [auxiliary + ' ' + participle
            for auxiliary in auxiliaries for participle in participles]


def _regular_forms(lemma, rules):
    pronominal = lemma.endswith('se')
    base = lemma[:-2] if pronominal else lemma
    require(base.endswith(('ar', 'er', 'ir')), f'Unsupported regular gap ending: {lemma}')
    forms = {}
    for category in FINITE:
        forms[category] = {}
        for subject in rules['subjects']:
            generated = (_regular_compound(base, category, subject, rules)
                         if category in COMPOUND
                         else _regular_bare(base, category, subject, rules))
            generated = _variants(generated)
            if generated:
                forms[category][subject] = generated
        if not forms[category]:
            forms.pop(category)
    for category in ('affirmative-command', 'negative-command'):
        forms[category] = {}
        for subject, _, _ in COMMANDS:
            generated = _variants(_regular_bare(base, category, subject, rules))
            if generated:
                forms[category][subject] = generated
    for category in ('infinitive', 'gerund', 'participle'):
        forms[category] = _variants(_regular_bare(base, category, '', rules))
    if forms.get('participle'):
        forms['compound-infinitive'] = ['haber ' + form for form in forms['participle']]
        forms['compound-gerund'] = ['habiendo ' + form for form in forms['participle']]
    return _attach_pronominal(forms, pronominal) if pronominal else forms


def _attach_pronominal(forms, pronominal):
    if not pronominal:
        return forms
    attached = {}
    for category, value in forms.items():
        if category == 'participle':
            attached[category] = list(value)
            continue
        if isinstance(value, dict):
            attached[category] = {}
            for subject, alternatives in value.items():
                clitic = CLITICS[subject]
                if category in ('infinitive', 'gerund', 'affirmative-command'):
                    attached[category][subject] = [
                        _attach(form, clitic, subject, category) for form in alternatives]
                elif category == 'negative-command':
                    attached[category][subject] = [
                        'no ' + clitic + ' ' + form[3:] for form in alternatives]
                else:
                    attached[category][subject] = [
                        clitic + ' ' + form for form in alternatives]
            continue
        if category == 'infinitive':
            attached[category] = [form + 'se' for form in value]
        elif category == 'gerund':
            attached[category] = [_attach(form, 'se', 'el', category) for form in value]
        elif category == 'compound-infinitive':
            attached[category] = ['haberse ' + form.split(' ', 1)[1] for form in value]
        elif category == 'compound-gerund':
            attached[category] = ['habiéndose ' + form.split(' ', 1)[1] for form in value]
    return attached


def _provenance(kind, *, basis=None, rules=None):
    provenance = {'kind': kind, 'inference': True}
    if kind in ('prefix_inference', 'irregular_family_inference') and basis:
        provenance.update(basis)
    if kind == 'regular_fallback_inference' and rules is not None:
        provenance.update({'source_id': 'production-rules', 'rules_version': rules.get('version'),
                           'rules_sha256': fingerprint(rules)})
    return provenance


def generate_record(entry, by_identity, by_lemma, rules):
    lemma = entry['lemma']
    prefix = _prefix_basis(lemma, by_lemma)
    if prefix is not None:
        affix, base_lemma, base = prefix
        forms = _prefix_forms(base, affix)
        provenance = _provenance('prefix_inference', basis={
            'prefix': affix, 'base_lemma': base_lemma,
            'base_entry_id': base['entry_id'],
            'base_provenance': base.get('provenance', {}),
            'base_forms_sha256': fingerprint(base['forms']),
        })
        paradigm = 'inferred-prefix'
    else:
        family = _family_basis(lemma, by_lemma)
        if family is not None:
            suffix, model_lemma, mode, old, new, model, forms = family
            provenance = _provenance('irregular_family_inference', basis={
                'family_suffix': suffix, 'family_model': model_lemma,
                'family_mode': mode, 'model_entry_id': model['entry_id'],
                'model_provenance': model.get('provenance', {}),
                'model_replaced': old, 'model_replacement': new,
                'model_forms_sha256': fingerprint(model['forms']),
            })
            paradigm = 'inferred-irregular-family'
            base_lemma = lemma
        else:
            forms = _regular_forms(lemma, rules)
            provenance = _provenance('regular_fallback_inference', rules=rules)
            paradigm = 'inferred-regular'
            base_lemma = lemma
    require(forms, f'Gap generation produced no forms: {lemma}')
    return {
        'entry_id': entry['id'], 'lemma': lemma, 'version': VERSION,
        'base_lemma': base_lemma, 'pronominal': lemma.endswith('se'),
        'paradigm': paradigm, 'english': {}, 'senses': [],
        'principal_parts': {
            'gerund': (forms.get('gerund') or [None])[0],
            'participle': (forms.get('participle') or [None])[0],
        },
        'forms': forms, 'overrides': {}, 'gloss_overrides': {},
        'usage_restrictions': [], 'status': 'lean_partial', 'unresolved': [],
        'provenance': provenance,
    }


TENSES = ('present', 'preterite', 'imperfect', 'future', 'conditional')


def _reference_form(item):
    value = item.get('form')
    tags = set(item.get('tags') or [])
    if (not isinstance(value, str) or not value.strip() or value == '-' or
            tags & {'combined-form', 'table-tags', 'inflection-template',
                    'canonical', 'class'} or
            any(tag.startswith('object-') for tag in tags)):
        return None
    if 'infinitive' in tags:
        return 'infinitive', None
    if 'gerund' in tags:
        return 'gerund', None
    if ('participle' in tags and 'past' in tags and
            not tags & {'masculine', 'feminine', 'plural'}):
        return 'participle', None
    if 'imperative' in tags:
        category = 'negative-command' if 'negative' in tags else 'affirmative-command'
        if 'formal' in tags and 'singular' in tags:
            subject = 'usted'
        elif 'formal' in tags and 'plural' in tags:
            subject = 'ustedes'
        elif 'first-person' in tags and 'plural' in tags:
            subject = 'nosotros'
        elif 'second-person' in tags and 'plural' in tags:
            subject = 'vosotros'
        elif 'vos-form' in tags:
            subject = 'vos'
        elif 'third-person' in tags and 'singular' in tags:
            subject = 'usted'
        elif 'third-person' in tags and 'plural' in tags:
            subject = 'ustedes'
        elif 'second-person' in tags and 'singular' in tags:
            subject = 'tu'
        else:
            return None
        return category, subject
    if 'subjunctive' in tags:
        category = next((name + '-subjunctive' for name in ('present', 'imperfect', 'future')
                         if name in tags), None)
    elif 'indicative' in tags:
        category = next((name for name in TENSES if name in tags), None)
    else:
        category = None
    if category is None:
        return None
    if 'first-person' in tags and 'singular' in tags:
        subject = 'yo'
    elif 'first-person' in tags and 'plural' in tags:
        subject = 'nosotros'
    elif 'second-person' in tags and 'plural' in tags:
        subject = 'vosotros'
    elif 'third-person' in tags and 'singular' in tags:
        subject = 'el'
    elif 'third-person' in tags and 'plural' in tags:
        subject = 'ellos'
    elif 'second-person' in tags and 'singular' in tags:
        subject = 'vos' if 'vos-form' in tags else 'tu'
    else:
        return None
    return category, subject


def _add_reference(forms, item):
    mapped = _reference_form(item)
    if mapped is None:
        return
    category, subject = mapped
    value = item['form']
    if subject is None:
        forms.setdefault(category, []).append(value)
    else:
        forms.setdefault(category, {}).setdefault(subject, []).append(value)


def _merge_explicit_forms(forms, form_sources, mapped):
    for category, value in mapped['forms'].items():
        if isinstance(value, dict):
            target = forms.setdefault(category, {})
            target_sources = form_sources.setdefault(category, {})
            for subject, alternatives in value.items():
                target.setdefault(subject, []).extend(alternatives)
                target_sources.setdefault(subject, []).extend(
                    mapped['form_sources'][category][subject])
        else:
            forms.setdefault(category, []).extend(value)
            form_sources.setdefault(category, []).extend(
                mapped['form_sources'][category])


def _apply_explicit_forms(record, reference_entry):
    explicit = reference_entry.get('explicit') if isinstance(reference_entry, dict) else None
    if not explicit or not explicit.get('forms'):
        return record
    forms = record['forms']
    previous_participles = _variants(forms.get('participle') or [])
    applied = []
    applied_subjects = defaultdict(set)
    for category, value in explicit['forms'].items():
        if isinstance(value, dict):
            target = forms.setdefault(category, {})
            for subject, alternatives in value.items():
                alternatives = _variants(alternatives)
                if alternatives:
                    target[subject] = alternatives
                    applied.append({'category': category, 'subject': subject})
                    applied_subjects[category].add(subject)
        else:
            alternatives = _variants(value)
            if alternatives:
                forms[category] = alternatives
                applied.append({'category': category, 'subject': None})
    if not applied:
        return record
    if any(item['category'] == 'participle' for item in applied):
        _regenerate_compound_participles(forms, previous_participles)
    command_subjects = {subject for subject, _, _ in COMMANDS}
    derived = []
    present_subjunctive = forms.get('present-subjunctive')
    if (isinstance(present_subjunctive, dict) and
            'tu' in applied_subjects['present-subjunctive'] and
            'vos' not in applied_subjects['present-subjunctive']):
        present_subjunctive['vos'] = list(present_subjunctive['tu'])
        applied_subjects['present-subjunctive'].add('vos')
        derived.append({'category': 'present-subjunctive', 'subject': 'vos',
                        'from': {'category': 'present-subjunctive', 'subject': 'tu'}})
    subjects = [subject for subject, _, _ in COMMANDS
                if subject in applied_subjects['present-subjunctive']]
    negative_commands = forms.get('negative-command')
    if subjects and not isinstance(negative_commands, dict):
        negative_commands = forms['negative-command'] = {}
    for subject in subjects:
        if subject in applied_subjects['negative-command']:
            continue
        clitic = CLITICS[subject] if record.get('pronominal') else None
        alternatives = []
        for form in forms['present-subjunctive'][subject]:
            core = form[len(clitic) + 1:] if clitic and form.startswith(clitic + ' ') else form
            alternatives.append('no ' + (clitic + ' ' if clitic else '') + core)
        negative_commands[subject] = _variants(alternatives)
        derived.append({'category': 'negative-command', 'subject': subject,
                        'from': {'category': 'present-subjunctive', 'subject': subject}})
    for category in ('gerund', 'participle'):
        alternatives = forms.get(category)
        if isinstance(alternatives, list) and alternatives:
            record.setdefault('principal_parts', {})[category] = alternatives[0]
    record['form_sources'] = explicit.get('form_sources', {})
    record['provenance']['explicit_forms'] = {
        **explicit.get('provenance', {}),
        'cells': applied,
        'derived': derived,
    }
    return record


def _regenerate_compound_participles(forms, previous_participles):
    participles = _variants(forms.get('participle') or [])
    if not participles:
        return
    previous_participles = sorted(_variants(previous_participles),
                                  key=len, reverse=True)

    def replace(form):
        for participle in previous_participles:
            if form.endswith(participle):
                return [form[:-len(participle)] + alternative
                        for alternative in participles]
        return [form]

    for category in COMPOUND:
        value = forms.get(category)
        if not isinstance(value, dict):
            continue
        forms[category] = {
            subject: _variants(
                [replacement
                 for form in alternatives
                 for replacement in replace(form)])
            for subject, alternatives in value.items()
        }
        forms[category] = {subject: alternatives
                           for subject, alternatives in forms[category].items()
                           if alternatives}
    for category in ('compound-infinitive', 'compound-gerund'):
        value = forms.get(category)
        if isinstance(value, list):
            forms[category] = _variants(
                [replacement
                 for form in value
                 for replacement in replace(form)])


def _verify_archive(path, expected):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    require(digest.hexdigest() == expected, 'Gap reference archive changed')


def read_reference_forms(lemmas, *, root=ROOT):
    """Read archive forms for target lemmas as an independent reference.

    Explicit cells are returned for later overlay and keep their source
    provenance there; generated records retain their own inference provenance.
    """
    lemmas = set(lemmas)
    if not lemmas:
        return {}, {}
    root = Path(root)
    archive, path, sources_path = lean_forms._kaikki_archive(root)
    if not path.is_file():
        raise lean_forms.MissingSourceArchive(
            f'Required Kaikki/Wiktionary archive is missing: {path}. Refusing to '
            f'measure gap inference without its pinned reference. Restore the '
            f'bytes declared by {sources_path}.')
    _verify_archive(path, archive.get('sha256'))
    heads, inflected = defaultdict(list), defaultdict(list)
    with gzip.open(path, 'rb') as stream:
        for line_number, line in enumerate(stream, 1):
            if (b'"form_of"' not in line and b'"pos": "verb"' not in line and
                    b'"pos":"verb"' not in line):
                continue
            entry = json.loads(line)
            word = entry.get('word')
            line_sha256 = hashlib.sha256(line).hexdigest()
            if entry.get('pos') == 'verb' and entry.get('forms') and word in lemmas:
                heads[word].append((line_number, line_sha256, entry))
            for sense in entry.get('senses') or []:
                for item in sense.get('form_of') or []:
                    lemma = item.get('word') if isinstance(item, dict) else None
                    if lemma in lemmas:
                        inflected[lemma].append(
                            (word, line_number, line_sha256, sense, item))
    result = {}
    for lemma in lemmas:
        if lemma in heads:
            forms, form_sources, lines, entries = {}, {}, [], []
            for line_number, line_sha256, entry in heads[lemma]:
                lines.append(line_number)
                mapped = wiki_forms.map_entry(
                    entry, line=line_number, line_sha256=line_sha256,
                    source_version=archive.get('sha256'),
                    archive={'path': archive.get('path'), 'sha256': archive.get('sha256')})
                if mapped['forms']:
                    _merge_explicit_forms(forms, form_sources, mapped)
                    entries.append({
                        'line': line_number, 'lineSha256': line_sha256,
                        'kind': mapped['provenance']['kind'],
                    })
                else:
                    for item in entry['forms']:
                        _add_reference(forms, item)
            kind = 'verb_head'
        elif lemma in inflected:
            forms, form_sources, lines, entries = {}, {}, [], []
            for word, line_number, line_sha256, sense, item in inflected[lemma]:
                lines.append(line_number)
                tags = set(sense.get('tags') or []) - {'form-of'}
                key, _ = wiki_forms._classify(
                    {'form': word, 'tags': sorted(tags)})
                if key is None:
                    key = _reference_form({'form': word, 'tags': sorted(tags)})
                if key is None:
                    continue
                category, subject = key
                source = {
                    'constraints': wiki_forms._constraints(tags, pronominal=False),
                    'form': word, 'line': line_number,
                    'lineSha256': line_sha256,
                    'rawTags': list(item.get('raw_tags') or ()),
                    'source': item.get('source'), 'tags': sorted(tags),
                }
                if subject is None:
                    forms.setdefault(category, []).append(word)
                    form_sources.setdefault(category, []).append(source)
                else:
                    forms.setdefault(category, {}).setdefault(subject, []).append(word)
                    form_sources.setdefault(category, {}).setdefault(subject, []).append(source)
                entries.append({
                    'line': line_number, 'lineSha256': line_sha256,
                    'kind': 'inflected_entry',
                })
            kind = 'inflected_entries'
        else:
            continue
        normal = {}
        for category, value in forms.items():
            if isinstance(value, dict):
                normal[category] = {subject: _variants(alternatives)
                                    for subject, alternatives in value.items()}
                normal[category] = {subject: alternatives for subject, alternatives in
                                    normal[category].items() if alternatives}
            else:
                normal[category] = _variants(value)
            if not normal[category]:
                normal.pop(category, None)
        if normal:
            result[lemma] = {'forms': normal, 'kind': kind,
                             'lines': sorted(set(lines)),
                             'explicit': {
                                 'forms': normal,
                                 'form_sources': form_sources,
                                 'provenance': {
                                     'source_id': SOURCE_ID,
                                     'source_version': archive.get('sha256'),
                                     'archive': str(path.relative_to(root)),
                                     'entries': entries,
                                 },
                             }}
    provenance = {
        'source_id': SOURCE_ID, 'source_version': archive.get('sha256'),
        'archive': str(path.relative_to(root)), 'sources_file': str(sources_path.relative_to(root)),
    }
    return result, provenance


def _project_reference(forms):
    projected = {}
    for category, value in forms.items():
        projected[category] = (
            {subject: set(alternatives) for subject, alternatives in value.items()}
            if isinstance(value, dict) else set(value))
    present = projected.get('present-subjunctive', {})
    if 'tu' in present:
        present.setdefault('vos', set(present['tu']))
    if present:
        command_subjects = {subject for subject, _, _ in COMMANDS}
        negative_commands = projected.setdefault('negative-command', {})
        for subject, alternatives in present.items():
            if subject in command_subjects:
                negative_commands.setdefault(
                    subject, {'no ' + form for form in alternatives})
    return projected


def _reference_coverage(records, reference):
    results = Counter()
    by_method, by_category = defaultdict(Counter), defaultdict(Counter)
    examples = []
    for record in records:
        reference_entry = reference.get(record['lemma'])
        if reference_entry is None:
            continue
        results['entries'] += 1
        method = record['provenance']['kind']
        by_method[method]['entries'] += 1
        entry_supported = True
        forms = _project_reference(reference_entry['forms'])
        generated = record['forms']
        for category, value in forms.items():
            if isinstance(value, dict):
                comparisons = value.items()
            else:
                comparisons = ((None, value),)
            for subject, expected in comparisons:
                supplied = (generated.get(category, {}).get(subject)
                            if subject is not None and isinstance(generated.get(category), dict)
                            else generated.get(category)
                            if subject is None and isinstance(generated.get(category), list)
                            else None)
                supplied = set(supplied or [])
                if not expected:
                    continue
                results['cells'] += 1
                by_method[method]['cells'] += 1
                by_category[category]['cells'] += 1
                supported = bool(supplied) and supplied <= expected
                results['supported'] += supported
                results['unsupported'] += not supported
                by_method[method]['supported'] += supported
                by_category[category]['supported'] += supported
                entry_supported = entry_supported and supported
                if not supported and len(examples) < 25:
                    examples.append({
                        'entryId': record['entry_id'], 'lemma': record['lemma'],
                        'method': method, 'category': category, 'subject': subject,
                        'expected': sorted(expected), 'generated': sorted(supplied),
                    })
        results['supportedEntries'] += entry_supported
        by_method[method]['supportedEntries'] += entry_supported
    cells, entries = results['cells'], results['entries']
    return {
        'entries': entries,
        'cells': cells,
        'supportedCells': results['supported'],
        'unsupportedCells': results['unsupported'],
        'supportedCellRate': results['supported'] / cells if cells else 0.0,
        'supportedEntries': results['supportedEntries'],
        'supportedEntryRate': results['supportedEntries'] / entries if entries else 0.0,
        'byMethod': {method: {
            'entries': value['entries'], 'cells': value['cells'],
            'supportedCells': value['supported'],
            'supportedCellRate': value['supported'] / value['cells'] if value['cells'] else 0.0,
            'supportedEntries': value['supportedEntries'],
        } for method, value in sorted(by_method.items())},
        'byCategory': {category: {
            'cells': value['cells'], 'supportedCells': value['supported'],
            'supportedCellRate': value['supported'] / value['cells'] if value['cells'] else 0.0,
        } for category, value in sorted(by_category.items())},
        'unsupportedExamples': examples,
    }


def build_gap_forms(*, root=ROOT, path=None, reference=None):
    root = Path(root)
    if path is None:
        path = root / GAP_FORMS.relative_to(ROOT)
    path = Path(path)
    inventory = read(root / 'corpus/inventory.json')
    matches = read(root / 'corpus/production/matches.json')
    rules = read(root / 'corpus/production/rules.json')
    by_identity, by_lemma = _known_records(root)
    entries = [entry for entry in inventory['entries']
               if entry['id'] not in by_identity and
               next((row for row in matches['entries'] if row['id'] == entry['id']),
                    {}).get('status') == 'source-gap']
    if reference is None:
        reference, reference_provenance = read_reference_forms(
            {entry['lemma'] for entry in entries}, root=root)
    else:
        reference_provenance = {'source_id': SOURCE_ID, 'source_version': 'test'}
    raw_records, records, unavailable = [], [], []
    for entry in entries:
        try:
            record = generate_record(entry, by_identity, by_lemma, rules)
            overlaid = _apply_explicit_forms(
                deepcopy(record), reference.get(entry['lemma']))
            raw_records.append(record)
            records.append(overlaid)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            unavailable.append({'id': entry['id'], 'lemma': entry['lemma'],
                                'reason': str(error)})
    inference = _reference_coverage(raw_records, reference)
    source_consistency = _reference_coverage(records, reference)
    require(inference['supportedCellRate'] >= MIN_REFERENCE_SUPPORTED_RATE,
            f'Generated gap forms fall below archive reference coverage: '
            f'{inference["supportedCellRate"]:.3f} < {MIN_REFERENCE_SUPPORTED_RATE:.3f}')
    method_counts = Counter(record['provenance']['kind'] for record in records)
    document = {
        'schemaVersion': 1, 'version': VERSION,
        'inventoryHash': fingerprint(inventory),
        'sourceMatchesHash': fingerprint(matches),
        'rulesHash': fingerprint(rules),
        'reference': {
            **reference_provenance,
            'entries': len(reference),
            'kinds': dict(sorted(Counter(item['kind'] for item in reference.values()).items())),
            'coverage': inference,
            'sourceConsistency': source_consistency,
        },
        'methodCounts': dict(sorted(method_counts.items())),
        'records': records,
        'unavailable': unavailable,
    }
    write(path, document)
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    output = args.root / GAP_FORMS.relative_to(ROOT)
    try:
        document = build_gap_forms(root=args.root, path=output)
    except (lean_forms.SourceRegistryError, lean_forms.MissingSourceArchive) as error:
        parser.exit(1, f'error: {error}\n')
    print(f"Wrote {len(document['records'])} inferred gap records "
          f"({len(document['unavailable'])} unavailable) to {output}.")
    reference = document['reference']
    print(f"Raw generated reference: {reference['coverage']['entries']} entries, "
          f"{reference['coverage']['supportedCellRate']:.1%} supported cells.")
    print(f"Post-overlay source consistency: {reference['sourceConsistency']['entries']} entries, "
          f"{reference['sourceConsistency']['supportedCellRate']:.1%} supported cells.")


if __name__ == '__main__':
    main()
