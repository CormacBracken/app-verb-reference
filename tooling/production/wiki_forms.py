"""Measure explicit Wiktionary conjugation forms for corpus gaps.

This module is deliberately standalone: it reads the pinned Kaikki archive and
the current inventory/lexicon/form-only manifests, maps only forms whose tags
identify one grammatical cell, and returns a measurement document. It returns
measurement records but does not write files.

Use ``measure(root=...)`` for the full gap document or ``read_gap_entries`` when
an integration only needs the inventory entries missing from both existing
corpus layers.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re

from tooling.corpus.common import fingerprint, read, require

ROOT = Path(__file__).resolve().parents[2]
SOURCE_ID = 'kaikki-Spanish-local'
VERSION = 'wiktionary-gap-forms-1'
INVENTORY = Path('corpus/inventory.json')
LEXICON = Path('corpus/production/lexicon.json')
FORM_ONLY = Path('corpus/lean/form-only.json')
SOURCES = Path('corpus/production/sources.json')

FINITE = {
    ('indicative', 'present'): 'present',
    ('indicative', 'preterite'): 'preterite',
    ('indicative', 'imperfect'): 'imperfect',
    ('indicative', 'future'): 'future',
    ('indicative', 'conditional'): 'conditional',
    ('subjunctive', 'present'): 'present-subjunctive',
    ('subjunctive', 'imperfect'): 'imperfect-subjunctive',
    ('subjunctive', 'future'): 'future-subjunctive',
}
CATEGORY_ORDER = (
    'present', 'preterite', 'imperfect', 'future', 'conditional',
    'present-subjunctive', 'imperfect-subjunctive', 'future-subjunctive',
    'affirmative-command', 'negative-command',
    'infinitive', 'gerund', 'participle',
)
FINITE_CATEGORIES = frozenset(FINITE.values()) | {
    'affirmative-command', 'negative-command',
}
SUBJECT_ORDER = (
    'yo', 'tu', 'vos', 'el', 'usted', 'nosotros', 'vosotros', 'ellos',
    'ustedes',
)
PERSON_TAGS = frozenset({'first-person', 'second-person', 'third-person'})
NUMBER_TAGS = frozenset({'singular', 'plural'})
TENSE_TAGS = frozenset({
    'present', 'preterite', 'imperfect', 'future', 'conditional',
})
REGION_TAGS = ('Argentina', 'Uruguay')
REGISTER_TAGS = ('formal', 'informal')
REGIONAL_FORM_TAGS = ('vos-form',)
ALLOWED_TAGS = frozenset({
    *PERSON_TAGS, *NUMBER_TAGS, *TENSE_TAGS,
    'second-person-semantically',
    'indicative', 'subjunctive', 'imperative', 'imperfect-se',
    'informal', 'formal', 'vos-form', 'negative',
    'infinitive', 'gerund', 'participle', 'past', 'masculine', 'feminine',
    'Argentina', 'Uruguay', 'alternative', 'rare', 'class',
    'combined-form', 'accusative', 'dative',
    'object-first-person', 'object-second-person', 'object-third-person',
    'object-singular', 'object-plural', 'with-tú', 'with-vos',
    'table-tags', 'inflection-template',
})
GRAMMATICAL_TAGS = frozenset({
    *PERSON_TAGS, *NUMBER_TAGS, *TENSE_TAGS,
    'second-person-semantically', 'indicative', 'subjunctive', 'imperative',
    'imperfect-se', 'infinitive', 'gerund', 'participle', 'past',
    'masculine', 'feminine', 'negative',
})


class SourceRegistryError(ValueError):
    """The pinned Kaikki source declaration is missing or malformed."""


class MissingSourceArchive(FileNotFoundError):
    """The exact pinned Kaikki archive is not available locally."""


def _records(document, path, *, label):
    records = document.get('records') if isinstance(document, dict) else None
    if not isinstance(records, list):
        raise ValueError(f'{label} is malformed: {path} must contain a records list')
    return records


def _record_ids(document, path, *, label):
    identities = set()
    for record in _records(document, path, label=label):
        if not isinstance(record, dict) or not isinstance(record.get('entry_id'), str):
            raise ValueError(f'{label} has a record without a string entry_id: {path}')
        identities.add(record['entry_id'])
    return identities


def read_gap_entries(*, root=ROOT):
    """Return inventory entries absent from both the lexicon and form-only corpus."""
    root = Path(root)
    inventory_path = root / INVENTORY
    lexicon_path = root / LEXICON
    form_only_path = root / FORM_ONLY
    inventory = read(inventory_path)
    entries = inventory.get('entries') if isinstance(inventory, dict) else None
    if not isinstance(entries, list):
        raise ValueError(f'Inventory is malformed: {inventory_path} must contain an entries list')
    existing = (_record_ids(read(lexicon_path), lexicon_path, label='Lexicon') |
                _record_ids(read(form_only_path), form_only_path, label='Form-only corpus'))
    gaps = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get('id'), str):
            raise ValueError(f'Inventory has an entry without a string id: {inventory_path}')
        if not isinstance(entry.get('lemma'), str) or not entry['lemma']:
            raise ValueError(f'Inventory has an entry without a lemma: {inventory_path}')
        if entry['id'] not in existing:
            gaps.append(entry)
    return gaps


def _kaikki_archive(root):
    sources_path = root / SOURCES
    if not sources_path.is_file():
        raise SourceRegistryError(
            f'Kaikki source registry is missing: {sources_path}. Refusing to '
            'measure Wiktionary forms without its pinned archive declaration.')
    try:
        document = read(sources_path)
    except (OSError, ValueError) as error:
        raise SourceRegistryError(
            f'Kaikki source registry is unreadable or invalid JSON: '
            f'{sources_path}: {error}') from error
    sources = document.get('sources') if isinstance(document, dict) else None
    if not isinstance(sources, list):
        raise SourceRegistryError(
            f'Kaikki source registry is malformed: {sources_path} must contain '
            'a sources list.')
    declarations = [item for item in sources
                    if isinstance(item, dict) and item.get('id') == SOURCE_ID]
    if not declarations:
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} is missing from {sources_path}.')
    if len(declarations) > 1:
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} is duplicated in {sources_path}. '
            'Refusing to guess which archive is pinned.')
    archive = declarations[0].get('archive')
    if not isinstance(archive, dict):
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} has no archive object in '
            f'{sources_path}.')
    archive_path = archive.get('path')
    digest = archive.get('sha256')
    if not isinstance(archive_path, str) or not archive_path.strip():
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} has no archive path in '
            f'{sources_path}.')
    relative_path = Path(archive_path.strip())
    if relative_path.is_absolute() or '..' in relative_path.parts:
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} has an invalid non-relative '
            f'archive path: {archive_path!r}.')
    if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise SourceRegistryError(
            f'Kaikki source declaration {SOURCE_ID!r} has an invalid sha256 in '
            f'{sources_path}.')
    return archive, root / relative_path, sources_path


def _hash_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _line_words(line):
    """Decode every JSON ``word`` value without parsing the whole line."""
    words = []
    position = 0
    while True:
        marker = line.find(b'"word"', position)
        if marker < 0:
            return words
        position = marker + 6
        colon = line.find(b':', position)
        if colon < 0:
            return words
        start = colon + 1
        while start < len(line) and line[start] in b' \t':
            start += 1
        if start >= len(line) or line[start] != 34:
            continue
        start += 1
        end = start
        while end < len(line):
            if line[end] == 92:
                end += 2
                continue
            if line[end] == 34:
                try:
                    words.append(json.loads(b'"' + line[start:end] + b'"'))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    pass
                break
            end += 1


def _scan_archive(path, lemmas):
    found = defaultdict(list)
    with gzip.open(path, 'rb') as stream:
        for line_number, line in enumerate(stream, 1):
            if b'"pos": "verb"' not in line and b'"pos":"verb"' not in line:
                continue
            words = _line_words(line)
            if not any(word in lemmas for word in words):
                continue
            try:
                entry = json.loads(line)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(
                    f'Kaikki archive contains invalid JSON at line {line_number}: '
                    f'{error}') from error
            word = entry.get('word')
            if entry.get('pos') != 'verb' or word not in lemmas:
                continue
            found[word].append({
                'entry': entry,
                'line': line_number,
                'lineSha256': hashlib.sha256(line).hexdigest(),
            })
    return found


def _explicit_form(value):
    if not isinstance(value, dict):
        return False
    form = value.get('form')
    tags = value.get('tags')
    if not isinstance(form, str) or not form.strip() or form.strip() == '-':
        return False
    return isinstance(tags, list) and bool(set(tags) & GRAMMATICAL_TAGS)


def _entry_has_explicit_forms(entry):
    forms = entry.get('forms') if isinstance(entry, dict) else None
    return isinstance(forms, list) and any(_explicit_form(value) for value in forms)


def _table_blocks(forms):
    if not isinstance(forms, list):
        return []
    starts = [index for index, value in enumerate(forms)
              if isinstance(value, dict) and
              'table-tags' in set(value.get('tags') or ())]
    blocks = []
    for block_number, start in enumerate(starts, 1):
        end = starts[block_number] if block_number < len(starts) else len(forms)
        block = forms[start:end]
        infinitive = next((
            value.get('form') for value in block
            if isinstance(value, dict) and
            set(value.get('tags') or ()) == {'infinitive'} and
            isinstance(value.get('form'), str)
        ), None)
        blocks.append({
            'block': block_number,
            'start': start,
            'infinitive': infinitive,
            'forms': block,
        })
    return blocks


def _select_table(entry, lemma):
    forms = entry.get('forms') if isinstance(entry, dict) else None
    if not isinstance(forms, list):
        return None, [], 0, True, 'no explicit forms'
    blocks = _table_blocks(forms)
    exact = [block for block in blocks if block['infinitive'] == lemma]
    if len(exact) > 1:
        return None, [], len(blocks), False, 'multiple matching conjugation tables'
    if exact:
        block = exact[0]
        return block, block['forms'], len(blocks), False, None
    if blocks:
        return None, forms[:blocks[0]['start']], len(blocks), True, None
    return None, forms, 0, True, None


def _subject_for(tags):
    persons = tags & PERSON_TAGS
    numbers = tags & NUMBER_TAGS
    if len(persons) != 1 or len(numbers) != 1:
        return None
    person = next(iter(persons))
    number = next(iter(numbers))
    formal = 'formal' in tags or 'second-person-semantically' in tags
    if person == 'first-person':
        if number == 'singular':
            return 'yo'
        return 'nosotros'
    if person == 'second-person':
        if number == 'singular':
            if 'vos-form' in tags:
                return 'vos'
            return 'usted' if formal else 'tu'
        return 'ustedes' if formal else 'vosotros'
    if number == 'singular':
        return 'usted' if formal else 'el'
    return 'ustedes' if formal else 'ellos'


def _classify(value, *, implied_mood=False):
    if not isinstance(value, dict):
        return None, 'non-object form'
    form = value.get('form')
    raw_tags = value.get('tags')
    if not isinstance(form, str) or not form.strip():
        return None, 'missing form text'
    if form.strip() == '-':
        return None, 'missing source form'
    if not isinstance(raw_tags, list) or not all(isinstance(tag, str) for tag in raw_tags):
        return None, 'missing or malformed tags'
    tags = set(raw_tags)
    if 'combined-form' in tags:
        return None, 'combined object form'
    if tags & {'table-tags', 'inflection-template'}:
        return None, 'table metadata'
    if 'class' in tags:
        return None, 'class annotation'
    if 'alternative' in tags:
        return None, 'lemma alternative'
    unknown = sorted(tags - ALLOWED_TAGS)
    if unknown:
        return None, 'unknown tags: ' + ', '.join(unknown)
    if 'participle' in tags:
        allowed = {'participle', 'past', 'masculine', 'singular',
                   'Argentina', 'Uruguay'}
        if 'past' not in tags:
            return None, 'participle without past'
        if tags & {'feminine', 'plural'}:
            return None, 'inflected participle'
        if not tags <= allowed:
            return None, 'unsupported participle tags'
        if 'masculine' in tags and 'singular' not in tags:
            return None, 'participle without singular number'
        return ('participle', None), None
    if 'infinitive' in tags:
        if tags != {'infinitive'}:
            return None, 'personal nonfinite form'
        return ('infinitive', None), None
    if 'gerund' in tags:
        if tags != {'gerund'}:
            return None, 'personal nonfinite form'
        return ('gerund', None), None
    if 'imperative' in tags:
        allowed = ({'imperative', 'negative', 'informal', 'formal', 'vos-form',
                    'second-person-semantically', 'Argentina', 'Uruguay'} |
                   PERSON_TAGS | NUMBER_TAGS)
        if not tags <= allowed:
            return None, 'unsupported imperative tags'
        subject = _subject_for(tags)
        if subject is None:
            return None, 'ambiguous imperative person or number'
        if subject in {'el', 'ellos'}:
            return None, 'ambiguous third-person imperative'
        category = 'negative-command' if 'negative' in tags else 'affirmative-command'
        return (category, subject), None
    if tags & {'infinitive', 'gerund', 'participle', 'past'}:
        return None, 'mixed finite/nonfinite tags'
    allowed = ({'indicative', 'subjunctive', 'imperfect-se', 'informal',
                'formal', 'vos-form', 'negative', 'second-person-semantically',
                'Argentina', 'Uruguay'} |
               PERSON_TAGS | NUMBER_TAGS | TENSE_TAGS)
    if not tags <= allowed:
        return None, 'unsupported finite tags'
    if 'negative' in tags:
        return None, 'negative outside imperative'
    moods = tags & {'indicative', 'subjunctive'}
    if len(moods) > 1:
        return None, 'multiple moods'
    tenses = tags & TENSE_TAGS
    if len(tenses) != 1:
        return None, 'ambiguous tense'
    tense = next(iter(tenses))
    if not moods:
        if not implied_mood or tense not in {'preterite', 'conditional'}:
            return None, 'ambiguous mood'
        mood = 'indicative'
    else:
        mood = next(iter(moods))
    category = FINITE.get((mood, tense))
    if category is None:
        return None, 'unsupported mood/tense combination'
    if 'imperfect-se' in tags and category != 'imperfect-subjunctive':
        return None, 'imperfect-se outside imperfect subjunctive'
    subject = _subject_for(tags)
    if subject is None:
        return None, 'ambiguous finite person or number'
    return (category, subject), None


def _expand_slash_form(value):
    """Exclude slash-delimited participles; their boundaries are unverified."""
    tags = set(value.get('tags') or ())
    form = value.get('form')
    if 'participle' not in tags or not isinstance(form, str) or '/' not in form:
        return [value], None
    return [], 'ambiguous slash alternatives'


def _constraints(tags, *, pronominal):
    return {
        'negative': 'negative' in tags,
        'pronominal': pronominal,
        'regions': [tag for tag in REGION_TAGS if tag in tags],
        'regionalForms': [tag for tag in REGIONAL_FORM_TAGS if tag in tags],
        'registers': [tag for tag in REGISTER_TAGS if tag in tags],
    }


def _negative_command_form(form):
    form = form.strip()
    if re.match(r'(?i)^no(?:\s|$)', form):
        return form
    return 'no ' + form


def _source_item(value, *, line, line_sha256, pronominal):
    tags = list(value.get('tags') or ())
    return {
        'constraints': _constraints(set(tags), pronominal=pronominal),
        'form': value['form'],
        'line': line,
        'lineSha256': line_sha256,
        'rawTags': list(value.get('raw_tags') or ()),
        'source': value.get('source'),
        'tags': tags,
    }


def _ordered_forms(cells, form_sources):
    forms = {}
    sources = {}
    for category in CATEGORY_ORDER:
        if category in FINITE_CATEGORIES:
            supplied = {}
            supplied_sources = {}
            for subject in SUBJECT_ORDER:
                items = cells.get((category, subject))
                if not items:
                    continue
                supplied[subject] = list(dict.fromkeys(
                    _negative_command_form(item['form'])
                    if category == 'negative-command' else item['form']
                    for item in items))
                supplied_sources[subject] = items
            if supplied:
                sources[category] = supplied_sources
                forms[category] = supplied
        else:
            items = cells.get((category, None))
            if items:
                sources[category] = items
                forms[category] = list(dict.fromkeys(item['form'] for item in items))
    form_sources.update(sources)
    return forms


def map_entry(source_entry, *, line, line_sha256, source_version,
              source_id=SOURCE_ID, archive=None):
    """Map one raw Kaikki verb entry to explicit, unambiguous corpus forms."""
    lemma = source_entry.get('word') if isinstance(source_entry, dict) else None
    if not isinstance(lemma, str) or not lemma:
        raise ValueError('Kaikki entry has no string word')
    table, source_forms, table_count, implied_mood, problem = _select_table(
        source_entry, lemma)
    if problem:
        return {
            'lemma': lemma,
            'base_lemma': lemma,
            'pronominal': lemma.endswith('se') and len(lemma) > 2,
            'forms': {},
            'form_sources': {},
            'lemma_alternatives': [],
            'skipped': {},
            'provenance': {
                'kind': 'wiktionary_explicit_forms',
                'source_id': source_id,
                'source_version': source_version,
                'line': line,
                'lineSha256': line_sha256,
                'tableInfinitive': None,
                'tableBlock': None,
                'tableBlocks': table_count,
                'problem': problem,
            },
        }

    table_infinitive = table.get('infinitive') if table else None
    pronominal = bool(table_infinitive and table_infinitive.endswith('se'))
    if table is None and lemma.endswith('se') and len(lemma) > 2:
        pronominal = True
    base_lemma = lemma[:-2] if pronominal and lemma.endswith('se') else lemma
    cells = defaultdict(list)
    seen = set()
    alternatives = []
    skipped = Counter()
    for value in source_forms if isinstance(source_forms, list) else []:
        if isinstance(value, dict) and set(value.get('tags') or ()) in (
                {'alternative'}, {'alternative', 'rare'}):
            form = value.get('form')
            if isinstance(form, str) and form.strip() and form.strip() != '-':
                alternatives.append(form)
            skipped['lemma alternative'] += 1
            continue
        expanded, problem = _expand_slash_form(value)
        if problem:
            skipped[problem] += 1
            continue
        for expanded_value in expanded:
            key, reason = _classify(expanded_value, implied_mood=implied_mood)
            if key is None:
                skipped[reason] += 1
                continue
            item = _source_item(expanded_value, line=line, line_sha256=line_sha256,
                                pronominal=pronominal)
            form = (_negative_command_form(item['form'])
                    if key[0] == 'negative-command' else item['form'])
            identity = (key, form, tuple(item['tags']), item['source'])
            if identity in seen:
                continue
            seen.add(identity)
            cells[key].append(item)

    form_sources = {}
    forms = _ordered_forms(cells, form_sources)
    record = {
        'lemma': lemma,
        'base_lemma': base_lemma,
        'pronominal': pronominal,
        'forms': forms,
        'form_sources': form_sources,
        'lemma_alternatives': list(dict.fromkeys(alternatives)),
        'skipped': dict(sorted(skipped.items())),
        'provenance': {
            'kind': 'wiktionary_explicit_forms',
            'source_id': source_id,
            'source_version': source_version,
            'line': line,
            'lineSha256': line_sha256,
            'tableInfinitive': table_infinitive,
            'tableBlock': table.get('block') if table else None,
            'tableBlocks': table_count,
        },
    }
    if archive is not None:
        record['provenance']['archive'] = archive
    return record


def _unique_entries(candidates):
    unique = {}
    for candidate in candidates:
        identity = json.dumps(candidate['entry'], ensure_ascii=False,
                              sort_keys=True, separators=(',', ':'))
        unique.setdefault(identity, candidate)
    return list(unique.values())


def _coverage(records, *, gaps, explicit, unavailable):
    by_category = {category: {'cells': 0, 'forms': 0, 'lemmaIds': set()}
                   for category in CATEGORY_ORDER}
    by_subject = {subject: {'cells': 0, 'forms': 0}
                  for subject in SUBJECT_ORDER}
    cells = forms = constrained = pronominal_forms = 0
    pronominal_lemmas = 0
    skipped = Counter()
    for record in records:
        if record['pronominal']:
            pronominal_lemmas += 1
        skipped.update(record['skipped'])
        for category, supplied in record['forms'].items():
            bucket = by_category[category]
            bucket['lemmaIds'].add(record['entry_id'])
            if category in FINITE_CATEGORIES:
                for subject, values in supplied.items():
                    bucket['cells'] += 1
                    bucket['forms'] += len(values)
                    cells += 1
                    forms += len(values)
                    by_subject[subject]['cells'] += 1
                    by_subject[subject]['forms'] += len(values)
                    for item in record['form_sources'][category][subject]:
                        constraints = item['constraints']
                        if (constraints['regions'] or constraints['regionalForms'] or
                                constraints['registers'] or constraints['negative']):
                            constrained += 1
                        if constraints['pronominal']:
                            pronominal_forms += 1
            else:
                bucket['cells'] += 1
                bucket['forms'] += len(supplied)
                cells += 1
                forms += len(supplied)
                for item in record['form_sources'][category]:
                    constraints = item['constraints']
                    if (constraints['regions'] or constraints['regionalForms'] or
                            constraints['registers'] or constraints['negative']):
                        constrained += 1
                    if constraints['pronominal']:
                        pronominal_forms += 1
    categories = {}
    for category in CATEGORY_ORDER:
        bucket = by_category[category]
        categories[category] = {
            'cells': bucket['cells'],
            'forms': bucket['forms'],
            'lemmas': len(bucket['lemmaIds']),
        }
    return {
        'gaps': gaps,
        'gapsWithExplicitForms': explicit,
        'mappedLemmas': len(records),
        'unavailableGaps': len(unavailable),
        'mappedCells': cells,
        'mappedForms': forms,
        'constrainedForms': constrained,
        'pronominalForms': pronominal_forms,
        'pronominalLemmas': pronominal_lemmas,
        'byCategory': categories,
        'bySubject': by_subject,
        'skippedReasons': dict(sorted(skipped.items())),
    }


def measure(*, root=ROOT):
    """Return a deterministic measurement of explicit forms for corpus gaps."""
    root = Path(root)
    inventory = read(root / INVENTORY)
    lexicon = read(root / LEXICON)
    form_only = read(root / FORM_ONLY)
    gaps = read_gap_entries(root=root)
    archive, path, registry = _kaikki_archive(root)
    if not path.is_file():
        raise MissingSourceArchive(
            f'Required Kaikki/Wiktionary archive is missing: {path}. Restore the '
            f'exact bytes declared by {registry} (source {SOURCE_ID}, sha256 '
            f'{archive.get("sha256")}); do not substitute another snapshot.')
    digest = _hash_file(path)
    require(digest == archive.get('sha256'), 'Wiktionary forms archive changed')
    if isinstance(archive.get('bytes'), int):
        require(path.stat().st_size == archive['bytes'],
                'Wiktionary forms archive byte size changed')
    lemmas = {entry['lemma'] for entry in gaps}
    found = _scan_archive(path, lemmas)
    records = []
    unavailable = []
    explicit_count = 0
    for gap in gaps:
        candidates = _unique_entries(found.get(gap['lemma'], []))
        explicit = [candidate for candidate in candidates
                    if _entry_has_explicit_forms(candidate['entry'])]
        if not explicit:
            unavailable.append({
                'entry_id': gap['id'],
                'lemma': gap['lemma'],
                'reason': 'no explicit verb forms in pinned archive',
            })
            continue
        explicit_count += 1
        if len(explicit) > 1:
            unavailable.append({
                'entry_id': gap['id'],
                'lemma': gap['lemma'],
                'reason': 'ambiguous duplicate verb entries in pinned archive',
            })
            continue
        candidate = explicit[0]
        record = map_entry(
            candidate['entry'], line=candidate['line'],
            line_sha256=candidate['lineSha256'], source_version=digest,
            archive={'path': archive.get('path'), 'sha256': digest})
        if not record['forms']:
            reason = record['provenance'].get('problem') or 'no unambiguous forms'
            unavailable.append({
                'entry_id': gap['id'],
                'lemma': gap['lemma'],
                'reason': reason + ' in pinned archive',
            })
            continue
        records.append({'entry_id': gap['id'], **record})

    return {
        'schemaVersion': 1,
        'version': VERSION,
        'mappingPolicy': (
            'Exact inventory lemma match; only the explicit conjugation table '
            'whose infinitive equals the lemma is used. Forms with one complete '
            'mood/tense/person/number or nonfinite reading are mapped. Combined '
            'object forms, personal nonfinite forms, inflected feminine/plural '
            'participles and ambiguous third-person imperatives are excluded. '
             'Slash-delimited participle forms are excluded because their '
             'boundaries cannot be verified without risking another verb; '
             'generated forms supply any excluded cell. '
            'Distinct source forms under one cell are retained as alternatives.'
        ),
        'source': {
            'id': SOURCE_ID,
            'version': digest,
            'archive': {**archive, 'actualBytes': path.stat().st_size},
        },
        'inventoryHash': fingerprint(inventory),
        'lexiconHash': fingerprint(lexicon),
        'formOnlyHash': fingerprint(form_only),
        'gapsHash': fingerprint(gaps),
        'coverage': _coverage(records, gaps=len(gaps), explicit=explicit_count,
                              unavailable=unavailable),
        'records': records,
        'unavailable': unavailable,
    }


build = measure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        document = measure(root=args.root)
    except (SourceRegistryError, MissingSourceArchive, ValueError) as error:
        parser.exit(1, f'error: {error}\n')
    print(json.dumps({
        'source': document['source'],
        'coverage': document['coverage'],
    }, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
