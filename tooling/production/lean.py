"""Lean offline packaging from preserved and generated entries; no review gate."""
from pathlib import Path
from collections import Counter
import os
import re
import shutil
import tempfile
import json
import copy
import hashlib

from tooling.benchmark.runner import mechanical
from tooling.benchmark.expand import _glosses
from tooling.corpus.common import fingerprint, read, require, write
from tooling.corpus.inventory import cell_id
from tooling.corpus.validation import validate_candidate
from tooling.production.compact import decode_entry, payload_from_compact
from tooling.production.partial import expand_generated_entry
from tooling.production.runner import ROOT, _write_bundle, expand_production_entry

PRESERVED_MANIFEST = ROOT / 'corpus/lean/preserved.json'
REPRESENTATIVE_MANIFEST = ROOT / 'corpus/lean/representative.json'
FULL_MANIFEST = ROOT / 'corpus/lean/full.json'
FORM_ONLY = ROOT / 'corpus/lean/form-only.json'
GAP_FORMS = ROOT / 'corpus/lean/gap-forms.json'
FORM_ONLY_VERSION = 'lean-source-forms-1'
GAP_FORMS_VERSION = 'lean-gap-forms-1'
GAP_INFERENCE_KINDS = frozenset({
    'prefix_inference', 'irregular_family_inference', 'regular_fallback_inference',
})
GAP_PROVENANCE_FIELDS = {
    'prefix_inference': ('prefix', 'base_lemma', 'base_entry_id', 'base_forms_sha256'),
    'irregular_family_inference': (
        'family_suffix', 'family_model', 'family_mode', 'model_entry_id',
        'model_forms_sha256'),
    'regular_fallback_inference': ('source_id', 'rules_version', 'rules_sha256'),
}
GAP_SOURCE_FIELDS = {
    'prefix_inference': ('base_entry_id', 'base_forms_sha256', 'base'),
    'irregular_family_inference': ('model_entry_id', 'model_forms_sha256', 'model'),
}
FULL_REVIEW_SCOPE = ('Full lean corpus from preserved and deterministic source forms; '
                     'not a complete linguistic review or release authorization.')
REPRESENTATIVE_REVIEW_SCOPE = ('Representative generation and lookup only; not a full '
                               'linguistic review or release authorization.')
FORM_ONLY_PACKAGING = 'lean-full'
SHORT_MEANING_LIMIT = 240
REPRESENTATIVE_CASES = {
    'es:entry-06269': ('irregular', 'regional'),
    'es:entry-05698': ('regular', 'regional'),
    'es:entry-10225': ('regular', 'regional'),
    'es:entry-02253': ('regular', 'regional'),
    'es:entry-02745': ('pronominal', 'regular', 'regional', 'absence'),
}


def provenance_marker(record, *, preserved=True):
    """Keep a compact internal source-versus-generated marker on the entry."""
    provenance = record.get('provenance')
    provenance = provenance if isinstance(provenance, dict) else {}
    kind = provenance.get('kind') if isinstance(provenance.get('kind'), str) else 'generated'
    marker = {
        'kind': kind,
        'origin': 'source' if kind.startswith('source_attested') else 'generated',
        'inferred': 'inference' in kind or bool(provenance.get('inferences')),
        'preserved': preserved,
    }
    if isinstance(provenance.get('source_id'), str):
        marker['sourceId'] = provenance['source_id']
    if isinstance(provenance.get('source_version'), str):
        marker['sourceVersion'] = provenance['source_version']
    meaning = record.get('meaning_provenance')
    if isinstance(meaning, dict):
        compact = {key: bool(meaning.get(key))
                   for key in ('wiktionary', 'savedDecision', 'umansDraft', 'reviewedDecision')}
        for key in ('shortMeaningSource', 'englishSource'):
            value = meaning.get(key)
            if isinstance(value, str) and value.strip():
                compact[key] = value
        if any(compact.get(key) for key in ('wiktionary', 'savedDecision', 'umansDraft', 'reviewedDecision')):
            marker['meaning'] = compact
    return marker


def _manifest_header(document, label):
    require(isinstance(document, dict) and document.get('schemaVersion') == 1,
            f'Invalid lean {label} manifest')
    entries = document.get('entries')
    require(isinstance(entries, list) and entries, f'Lean {label} manifest has no entries')
    identities = []
    for item in entries:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('lemma'), str) and
                isinstance(item.get('candidateHash'), str) and
                isinstance(item.get('provenance'), dict),
                f'Invalid lean {label} entry')
        marker = item['provenance']
        require(marker.get('origin') in ('source', 'generated') and
                isinstance(marker.get('preserved'), bool),
                f'Invalid lean {label} provenance')
        identities.append(item['id'])
    require(len(identities) == len(set(identities)), f'Duplicate lean {label} identity')
    return document


def preserved_manifest(path=PRESERVED_MANIFEST):
    manifest = _manifest_header(read(path), 'preservation')
    require(all(item['provenance']['preserved'] is True for item in manifest['entries']),
            'Preserved entry must be marked preserved')
    return manifest


def representative_manifest(path=REPRESENTATIVE_MANIFEST):
    manifest = _manifest_header(read(path), 'representative')
    for item in manifest['entries']:
        require(item['provenance']['preserved'] is False,
                'Generated representative cannot claim preservation')
        cases = item.get('cases')
        require(isinstance(cases, list) and cases and
                all(isinstance(case, str) and case.strip() for case in cases),
                'Representative entry needs case labels')
        if 'sourceEvidence' in item:
            require(isinstance(item['sourceEvidence'], str) and item['sourceEvidence'].strip(),
                    'Invalid representative source evidence')
        if 'shortMeaning' in item:
            require(isinstance(item['shortMeaning'], str) and item['shortMeaning'].strip(),
                    'Invalid representative short meaning')
    require(isinstance(manifest.get('reviewScope'), str) and manifest['reviewScope'].strip(),
            'Representative manifest needs its review scope')
    return manifest


def form_only_manifest(path=FORM_ONLY):
    """Validate pinned source form records without treating missing meaning as failure."""
    document = read(path)
    require(isinstance(document, dict) and document.get('schemaVersion') == 1 and
            document.get('version') == FORM_ONLY_VERSION,
            'Invalid lean form-only manifest')
    records, identities = document.get('records'), []
    require(isinstance(records, list), 'Lean form-only records must be an array')
    for record in records:
        require(isinstance(record, dict) and record.get('version') == FORM_ONLY_VERSION and
                isinstance(record.get('entry_id'), str) and
                isinstance(record.get('lemma'), str) and
                isinstance(record.get('forms'), dict),
                'Invalid lean form-only record')
        identities.append(record['entry_id'])
    require(len(identities) == len(set(identities)), 'Duplicate lean form-only identity')
    unavailable = document.get('unavailable', [])
    require(isinstance(unavailable, list), 'Lean form-only unavailable list must be an array')
    return document


def gap_forms_manifest(path=GAP_FORMS):
    """Validate inferred gap records without accepting them as source attestations."""
    document = read(path)
    require(isinstance(document, dict) and document.get('schemaVersion') == 1 and
            document.get('version') == GAP_FORMS_VERSION,
            'Invalid lean gap-form manifest')
    records, identities = document.get('records'), []
    require(isinstance(records, list), 'Lean gap-form records must be an array')
    for record in records:
        provenance = record.get('provenance') if isinstance(record, dict) else None
        kind = provenance.get('kind') if isinstance(provenance, dict) else None
        require(isinstance(record, dict) and record.get('version') == GAP_FORMS_VERSION and
                isinstance(record.get('entry_id'), str) and
                isinstance(record.get('lemma'), str) and
                isinstance(record.get('forms'), dict) and
                isinstance(provenance, dict) and
                kind in GAP_INFERENCE_KINDS and provenance.get('inference') is True,
                'Invalid lean gap-form record')
        require(all(isinstance(provenance.get(field), str) and provenance[field].strip()
                    for field in GAP_PROVENANCE_FIELDS[kind]),
                'Lean gap-form inference provenance is incomplete')
        identities.append(record['entry_id'])
    require(len(identities) == len(set(identities)), 'Duplicate lean gap-form identity')
    unavailable = document.get('unavailable', [])
    require(isinstance(unavailable, list), 'Lean gap-form unavailable list must be an array')
    return document


def full_manifest(path=FULL_MANIFEST):
    """Validate the full-corpus manifest and its coverage/omission declarations."""
    document = _manifest_header(read(path), 'full')
    require(isinstance(document.get('omitted'), list), 'Full manifest needs an omission list')
    require(isinstance(document.get('coverage'), dict), 'Full manifest needs coverage counts')
    identities, omitted = [], []
    for item in document['entries']:
        require(item.get('status') in ('preserved', 'generated'),
                'Invalid full manifest entry status')
        require((item['status'] == 'preserved') ==
                (item['provenance']['preserved'] is True),
                'Full manifest status and preservation disagree')
        identities.append(item['id'])
    for item in document['omitted']:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('lemma'), str) and
                isinstance(item.get('reason'), str) and item['reason'].strip(),
                'Invalid full omission entry')
        omitted.append(item['id'])
    require(len(omitted) == len(set(omitted)), 'Duplicate full omission identity')
    require(not set(identities) & set(omitted), 'Included and omitted identities overlap')
    require(document['coverage'].get('includedEntries') == len(identities) and
            document['coverage'].get('omittedEntries') == len(omitted),
            'Full manifest coverage counts disagree with its entries')
    return document


def _form_only_candidate(record, requirements, templates=None):
    """Map source forms onto required uses without inventing forms or absences.

    A Wiktionary gloss is lexical evidence only. Grammatical cell glosses require
    a saved/drafted five-form English inflection, never mechanical glossing.
    """
    nonfinite = ('infinitive', 'gerund', 'participle',
                 'compound-infinitive', 'compound-gerund')
    cells, contents = [], {}
    for use in requirements['build']['requiredUses']:
        category = use['categoryId'].split(':')[-1]
        subject = use.get('subjectId', '').split(':')[-1]
        if not subject and category not in nonfinite:
            # The source form-only paradigm omits existential haber; the
            # separately documented construction is retained in difficult.py.
            if record.get('lemma') == 'haber' and category == 'present':
                identity = cell_id(record['entry_id'], use['useId'])
                cells.append(dict(use, id=identity,
                                  realization={'kind': 'forms', 'alternatives': ['hay']}))
                contents[identity] = {'glosses': ['there is; there are']}
            continue
        supplied = record['forms'].get(category)
        alternatives = supplied.get(subject) if isinstance(supplied, dict) else supplied
        if not subject and isinstance(supplied, dict):
            alternatives = None
        alternatives = list(dict.fromkeys(
            value for value in (alternatives or []) if isinstance(value, str) and value.strip()))
        if not alternatives:
            continue
        glosses = []
        english = record.get('english')
        gloss_overrides = record.get('gloss_overrides', {})
        has_gloss_override = use['useId'] in gloss_overrides
        if has_gloss_override:
            override = gloss_overrides[use['useId']]
            if (not isinstance(override, list) or not override or
                    not all(isinstance(value, str) and value.strip() for value in override)):
                raise ValueError(f"Invalid form-only gloss override: {use['useId']}")
            glosses = list(dict.fromkeys(override))
        elif templates is not None and isinstance(english, dict):
            try:
                if category == 'affirmative-command' and subject == 'nosotros':
                    base = english['base'].replace('oneself', 'ourselves').replace("one's", 'our')
                    glosses = ['let us ' + base + '!']
                elif category == 'negative-command' and subject == 'nosotros':
                    base = english['base'].replace('oneself', 'ourselves').replace("one's", 'our')
                    if base.startswith('not '):
                        base = 'fail to ' + base[4:]
                    glosses = ['let us not ' + base + '!']
                else:
                    glosses = _glosses(english, category, subject, templates)
            except (ValueError, KeyError, TypeError, IndexError):
                glosses = []
        identity = cell_id(record['entry_id'], use['useId'])
        cell = dict(use, id=identity,
                    realization={'kind': 'forms', 'alternatives': alternatives})
        cells.append(cell)
        contents[identity] = {'glosses': list(dict.fromkeys(glosses))}
    return {'detail': {'schemaVersion': 1, 'entryId': record['entry_id'], 'cells': cells},
            'contents': [{'schemaVersion': 1, 'entryId': record['entry_id'],
                          'userLanguage': 'en', 'cells': contents}]}


def _candidate(record, requirements, rules, templates, *, complete, require_gloss,
               allow_missing_gloss=False):
    suppression = record.get('forms_suppressed')
    if suppression:
        require(isinstance(suppression, dict) and
                isinstance(suppression.get('reason'), str) and suppression['reason'].strip() and
                isinstance(suppression.get('sources'), list) and suppression['sources'] and
                not record.get('forms'),
                f'Invalid form suppression metadata: {record["entry_id"]}')
        candidate = {
            'detail': {'schemaVersion': 1, 'entryId': record['entry_id'], 'cells': []},
            'contents': [{'schemaVersion': 1, 'entryId': record['entry_id'],
                          'userLanguage': 'en', 'cells': {}}],
        }
    elif record.get('version') in (FORM_ONLY_VERSION, GAP_FORMS_VERSION):
        candidate = _form_only_candidate(record, requirements, templates)
    else:
        expand = expand_generated_entry if allow_missing_gloss else expand_production_entry
        candidate = expand(record, requirements, rules, templates)['candidate']
    entry = {'id': record['entry_id'], 'lemma': record['lemma']}
    errors = mechanical(entry, candidate, requirements['build']['requiredUses'],
                        complete=complete, require_gloss=require_gloss)
    require(not errors, f'Candidate failed mechanical checks: {record["entry_id"]}: {errors[:1]}')
    invalid = validate_candidate(entry, candidate, requirements['build']['requiredUses'],
                                 complete=complete, require_gloss=require_gloss)
    require(not invalid, f'Candidate is invalid: {record["entry_id"]}: {invalid[:1]}')
    return candidate


def _selection_cases(record):
    cases = []
    if record.get('pronominal'):
        cases.append('pronominal')
    paradigm = record.get('paradigm')
    cases.append('regular' if isinstance(paradigm, str) and paradigm.startswith('regular-')
                 else 'irregular')
    forms = record.get('forms')
    if isinstance(forms, dict) and any(isinstance(value, dict) and 'vos' in value
                                         for value in forms.values()):
        cases.append('regional')
    impersonal = record.get('impersonal')
    restrictions = record.get('restrictions')
    if (isinstance(impersonal, dict) and impersonal.get('kind') == 'absence') or restrictions:
        cases.append('absence')
    return tuple(dict.fromkeys(cases))


def _short_meaning(record):
    """Prefer the bounded curated meaning over concatenating every source sense."""
    curated = record.get('short_meaning')
    if isinstance(curated, str) and curated.strip():
        return curated.strip()
    meanings = [sense.get('meaning') for sense in record.get('senses', [])
                if isinstance(sense, dict) and isinstance(sense.get('meaning'), str) and
                sense['meaning'].strip()]
    text = '; '.join(dict.fromkeys(meanings))
    if len(text) <= SHORT_MEANING_LIMIT:
        return text
    cut = text[:SHORT_MEANING_LIMIT]
    boundary = max(cut.rfind('; '), cut.rfind(' '))
    return cut[:boundary if boundary > 0 else SHORT_MEANING_LIMIT].rstrip(' ;,')


def _merged_records(lexicon, form_only=None, gap_forms=None):
    records = {}
    for record in lexicon:
        identity = record.get('entry_id') if isinstance(record, dict) else None
        if identity is not None:
            require(identity not in records, 'Duplicate lexical identity')
            records[identity] = record
    for record in (form_only or {}).get('records', []):
        identity = record['entry_id']
        require(identity not in records, 'Duplicate source form-only identity')
        records[identity] = record
    for record in (gap_forms or {}).get('records', []):
        identity = record['entry_id']
        require(identity not in records, 'Duplicate inferred gap identity')
        records[identity] = record
    return records


def _apply_reviewed_glosses(records, inventory_path, *, allow_missing=False):
    """Apply the approved lexical decisions without changing source paradigms."""
    path = Path(inventory_path).parent / 'lean' / 'gloss-corrections.json'
    if not path.is_file():
        return records
    document = read(path)
    require(isinstance(document, dict) and document.get('schemaVersion') == 1 and
            isinstance(document.get('entries'), list), 'Invalid reviewed gloss decisions')
    if 'source' in document:
        source = Path(inventory_path).parent.parent / document['source']
        require(source.is_file() and
                hashlib.sha256(source.read_bytes()).hexdigest() == document.get('sourceSha256'),
                'Reviewed gloss CSV changed; regenerate the lexical decisions')
    updated = dict(records)
    seen = set()
    for decision in document['entries']:
        require(isinstance(decision, dict), 'Invalid reviewed gloss decision')
        identity = decision.get('entry_id')
        record = records.get(identity)
        if record is None and allow_missing:
            continue
        english = decision.get('english')
        require(identity not in seen and record is not None and
                record.get('lemma') == decision.get('lemma') and
                isinstance(decision.get('short_meaning'), str) and
                decision['short_meaning'].strip() and isinstance(english, dict) and
                all(isinstance(english.get(key), str) and english[key].strip()
                    for key in ('base', 'third', 'past', 'participle', 'gerund')),
                f'Invalid reviewed gloss decision: {identity}')
        seen.add(identity)
        record = copy.deepcopy(record)
        old_english = record.get('english') or {}
        record['short_meaning'] = decision['short_meaning']
        record['english'] = dict(english)
        meaning_provenance = record.get('meaning_provenance')
        if not isinstance(meaning_provenance, dict):
            meaning_provenance = {}
        meaning_provenance.update({
            'reviewedDecision': {'file': str(path), 'sourceSha256': document.get('sourceSha256')},
            'shortMeaningSource': 'reviewed-gloss-audit',
            'englishSource': 'reviewed-gloss-audit',
        })
        record['meaning_provenance'] = meaning_provenance
        overrides = record.get('gloss_overrides', {})
        if record['lemma'] == 'llover':
            overrides.update({'es:use-259': ['to rain'], 'es:use-260': ['raining'],
                              'es:use-261': ['rained'], 'es:use-262': ['to have rained'],
                              'es:use-263': ['having rained']})
        elif record['lemma'] not in ('ser', 'estar', 'poder'):
            old_base = old_english.get('base')
            if old_base:
                new_base = english['base'].replace('oneself', 'ourselves').replace("one's", 'our')
                for use_id, glosses in overrides.items():
                    if glosses == ['let us ' + old_base + '!']:
                        overrides[use_id] = ['let us ' + new_base + '!']
                    elif glosses == ['let us not ' + old_base + '!']:
                        negative_base = ('fail to ' + new_base[4:]
                                         if new_base.startswith('not ') else new_base)
                        overrides[use_id] = ['let us not ' + negative_base + '!']
            if record['lemma'] == 'conocer':
                for use_id, glosses in overrides.items():
                    overrides[use_id] = [gloss.replace('someone or a place',
                                                       'someone or somewhere')
                                         for gloss in glosses]
        updated[identity] = record
    return updated


def _validate_gap_sources(gap_forms, lexicon, form_only):
    """Reject inferred records whose saved base/model forms no longer match sources."""
    sources = _merged_records(lexicon, form_only)
    for record in gap_forms['records']:
        provenance = record['provenance']
        binding = GAP_SOURCE_FIELDS.get(provenance['kind'])
        if binding is None:
            continue
        identity_field, hash_field, label = binding
        source_id = provenance[identity_field]
        source = sources.get(source_id)
        require(source is not None,
                f'Inferred gap {label} source is missing: '
                f'{record["entry_id"]} -> {source_id}')
        require(isinstance(source.get('forms'), dict) and
                fingerprint(source['forms']) == provenance[hash_field],
                f'Inferred gap {label} forms changed: '
                f'{record["entry_id"]} -> {source_id}')


def _coverage(candidates, omitted):
    cells = [cell for candidate in candidates for cell in candidate['detail']['cells']]
    forms = [cell for cell in cells if cell['realization']['kind'] == 'forms']
    absences = [cell for cell in cells if cell['realization']['kind'] == 'absence']
    glossed = [cell for candidate in candidates for cell in candidate['contents'][0]['cells'].values()
               if cell.get('glosses')]
    reasons = Counter(item['reason'] for item in omitted)
    return {
        'includedEntries': len(candidates), 'omittedEntries': len(omitted),
        'includedCells': len(cells), 'formCells': len(forms),
        'absenceCells': len(absences), 'glossedCells': len(glossed),
        'entriesWithForms': sum(any(cell['realization']['kind'] == 'forms'
                                   for cell in candidate['detail']['cells'])
                               for candidate in candidates),
        'entriesWithAbsences': sum(any(cell['realization']['kind'] == 'absence'
                                      for cell in candidate['detail']['cells'])
                                  for candidate in candidates),
        'entriesWithGlosses': sum(any(meaning.get('glosses') for meaning in
                                     candidate['contents'][0]['cells'].values())
                                 for candidate in candidates),
        'omissionReasons': dict(sorted(reasons.items())),
    }


def _reject_review_evidence(value, label):
    """Reject a package that still depends on the retired per-entry review gate."""
    if isinstance(value, dict):
        require('reviewSnapshotHash' not in value,
                f'Lean {label} must not reference review evidence')
        for child in value.values():
            _reject_review_evidence(child, label)
    elif isinstance(value, list):
        for child in value:
            _reject_review_evidence(child, label)


def _loader_ids(document, catalogue_ids):
    """Bind the loader map to catalogue identity and generated module names."""
    text = document.read_text()
    matches = re.findall(r"^\s*'([^']+)': \(\) => import\('\./([^']+)\.js'\),$",
                         text, re.MULTILINE)
    require(len(matches) == len(catalogue_ids), 'Loader identities disagree with catalogue')
    require([identity for identity, _ in matches] == catalogue_ids,
            'Loaders must follow catalogue identity order')
    for identity, name in matches:
        require(name == identity.replace(':', '-'),
                f'Loader target disagrees with identity: {identity}')
        require((document.parent / (name + '.js')).is_file(),
                f'Loader target is missing: {name}.js')
        module = document.parent / (name + '.js')
        prefix, suffix = 'export default JSON.parse(', ');\n'
        text = module.read_text()
        require(text.startswith(prefix) and text.endswith(suffix),
                f'Invalid loader payload: {name}.js')
        serialized = json.loads(text[len(prefix):-len(suffix)])
        require(isinstance(serialized, str), f'Invalid loader payload: {name}.js')
        yield identity, json.loads(serialized)


def validate_lean_bundle(destination, inventory_path=None, requirements_path=None):
    """Validate the complete lean package before it replaces a public bundle."""
    destination = Path(destination)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    require(destination.is_dir(), 'Lean bundle directory is missing')
    inventory, requirements = read(inventory_path), read(requirements_path)
    entries = inventory.get('entries') if isinstance(inventory, dict) else None
    require(isinstance(entries, list) and entries, 'Lean inventory has no entries')
    identities = []
    for entry in entries:
        require(isinstance(entry, dict) and isinstance(entry.get('id'), str) and
                isinstance(entry.get('lemma'), str) and
                type(entry.get('count')) is int,
                'Invalid lean inventory entry')
        identities.append(entry['id'])
    require(len(identities) == len(set(identities)), 'Duplicate lean inventory identity')
    require(entries == sorted(entries, key=lambda entry: (-entry['count'], entry['lemma'])),
            'Inventory frequency order changed')
    registry = {entry['id']: entry for entry in entries}

    required_uses = requirements.get('build', {}).get('requiredUses')
    require(isinstance(required_uses, list) and required_uses,
            'Lean requirements have no required uses')
    uses, use_ids = {}, []
    for use in required_uses:
        require(isinstance(use, dict) and isinstance(use.get('useId'), str) and
                isinstance(use.get('categoryId'), str), 'Invalid required use')
        use_ids.append(use['useId'])
        uses[use['useId']] = use
    require(len(use_ids) == len(set(use_ids)), 'Duplicate required use identity')

    for name in ('build.json', 'catalogue.json', 'manifest.json', 'coverage.json',
                 'checkpoint.json', 'metadata.js', 'chunkIndex.json',
                 'chunkModules.js'):
        require((destination / name).is_file(), f'Lean bundle is missing {name}')
    require((destination / 'chunks').is_dir(), 'Lean bundle is missing its entry chunks')
    build = read(destination / 'build.json')
    catalogue = read(destination / 'catalogue.json')
    manifest = read(destination / 'manifest.json')
    coverage = read(destination / 'coverage.json')
    checkpoint = read(destination / 'checkpoint.json')
    for label, document in (('build', build), ('catalogue', catalogue),
                            ('manifest', manifest), ('coverage', coverage),
                            ('checkpoint', checkpoint)):
        _reject_review_evidence(document, label)
    expected_build = dict(requirements['build'])
    expected_build['contentVersion'] = build.get('contentVersion')
    require(isinstance(build, dict) and build == expected_build, 'Lean build definition changed')
    require(isinstance(manifest, dict) and manifest.get('schemaVersion') == 1,
            'Invalid lean manifest')
    require(isinstance(coverage, dict) and coverage.get('schemaVersion') == 1,
            'Invalid lean coverage')
    require(isinstance(checkpoint, dict), 'Invalid lean checkpoint')
    inventory_hash, requirements_hash = fingerprint(inventory), fingerprint(requirements)
    require(manifest.get('inventoryHash') == inventory_hash,
            'Lean manifest inventory changed')
    require(manifest.get('requirementsHash') == requirements_hash,
            'Lean manifest requirements changed')
    packaging = manifest.get('packaging')
    require(packaging in ('lean-full', 'lean-representative', 'lean-preserved'),
            'Unknown lean packaging')
    require(coverage.get('packaging') == packaging, 'Lean packaging disagrees with coverage')

    require(isinstance(catalogue, list) and catalogue, 'Lean catalogue has no entries')
    catalogue_ids, catalogue_registry = [], {}
    for item in catalogue:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('infinitive'), str) and
                isinstance(item.get('source'), dict) and
                item['id'] in registry, 'Invalid lean catalogue entry')
        if 'shortMeaning' in item:
            require(isinstance(item['shortMeaning'], str) and
                    item['shortMeaning'].strip(), 'Invalid lean catalogue short meaning')
        catalogue_ids.append(item['id'])
        catalogue_registry[item['id']] = item
    require(len(catalogue_ids) == len(set(catalogue_ids)), 'Duplicate lean catalogue identity')
    catalogue_set = set(catalogue_ids)
    require(catalogue_ids == [entry['id'] for entry in entries
                              if entry['id'] in catalogue_set],
            'Catalogue order disagrees with inventory frequency order')

    manifest_entries = manifest.get('entries')
    require(isinstance(manifest_entries, list) and manifest_entries,
            'Lean manifest has no entries')
    manifest_ids = []
    manifest_registry = {}
    for item in manifest_entries:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('candidateHash'), str) and
                isinstance(item.get('provenance'), dict) and
                item.get('status') in ('preserved', 'generated'),
                'Invalid lean manifest entry')
        identity = item['id']
        require(identity in registry, f'Manifest identity is missing from inventory: {identity}')
        require(item.get('lemma', registry[identity]['lemma']) == registry[identity]['lemma'],
                f'Manifest lemma disagrees with inventory: {identity}')
        require(catalogue_registry.get(identity, {}).get('infinitive') == registry[identity]['lemma'] and
                catalogue_registry.get(identity, {}).get('source', {}).get('lemma') ==
                registry[identity]['lemma'],
                f'Catalogue lemma disagrees with manifest: {identity}')
        require(catalogue_registry[identity]['source'].get('snapshot') == inventory_hash,
                f'Catalogue source snapshot changed: {identity}')
        marker = item['provenance']
        require(marker.get('origin') in ('source', 'generated') and
                isinstance(marker.get('preserved'), bool) and
                (item['status'] == 'preserved') == (marker['preserved'] is True),
                f'Manifest preservation marker changed: {identity}')
        manifest_ids.append(identity)
        manifest_registry[identity] = item
    require(len(manifest_ids) == len(set(manifest_ids)), 'Duplicate lean manifest identity')
    require(manifest_ids == catalogue_ids, 'Lean manifest and catalogue identities disagree')
    require(manifest.get('preservedEntries') ==
            sum(item['status'] == 'preserved' for item in manifest_entries) and
            manifest.get('generatedEntries') ==
            sum(item['status'] == 'generated' for item in manifest_entries),
            'Lean manifest status counts disagree with its entries')

    omitted = manifest.get('omittedEntries', [])
    require(isinstance(omitted, list), 'Lean omitted entries must be an array')
    omitted_ids = []
    for item in omitted:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('lemma'), str) and
                isinstance(item.get('reason'), str) and item['reason'].strip() and
                item['id'] in registry and item['lemma'] == registry[item['id']]['lemma'],
                'Invalid lean omitted entry')
        omitted_ids.append(item['id'])
    require(len(omitted_ids) == len(set(omitted_ids)), 'Duplicate lean omitted identity')
    require(not set(omitted_ids) & set(catalogue_ids),
            'Included and omitted identities overlap')
    coverage_omitted = coverage.get('omitted', [])
    require(isinstance(coverage_omitted, list), 'Lean coverage omissions must be an array')
    require([item.get('id') for item in coverage_omitted] == omitted_ids,
            'Lean coverage omissions disagree with manifest')
    if packaging == 'lean-full':
        require(set(catalogue_ids) | set(omitted_ids) == set(identities),
                'Full lean coverage must account for every inventory identity')
        require(len(catalogue_ids) + len(omitted_ids) == len(identities),
                'Full lean coverage overlaps or omits inventory identities')
        omitted_set = set(omitted_ids)
        require(omitted_ids == [entry['id'] for entry in entries
                                if entry['id'] in omitted_set],
                'Omitted entries must follow inventory frequency order')
        require(isinstance(manifest.get('fullManifestHash'), str) and
                isinstance(manifest.get('formOnlyManifestHash'), str),
                'Full lean manifest provenance is incomplete')
        if 'gapFormManifestHash' in manifest:
            require(isinstance(manifest['gapFormManifestHash'], str) and
                    manifest['gapFormManifestHash'],
                    'Lean gap-form manifest provenance is invalid')
    else:
        require(not omitted_ids, 'Non-full lean package cannot declare omitted entries')

    chunk_index = read(destination / 'chunkIndex.json')
    require(isinstance(chunk_index, dict) and set(chunk_index) == set(catalogue_ids),
            'Chunk index disagrees with catalogue')
    chunk_names = {f'corpus-{number:03d}.vdata' for number in set(chunk_index.values())}
    stored_chunks = {path.name for path in (destination / 'chunks').glob('*.vdata')}
    require(stored_chunks == chunk_names,
            'Lean package contains missing or unexpected entry chunks')
    modules_text = (destination / 'chunkModules.js').read_text()
    module_names = re.findall(r"require\('\./chunks/([^']+\.vdata)'\)", modules_text)
    require(module_names == sorted(chunk_names),
            'Chunk module registry disagrees with chunk files')
    chunks = {}

    def chunk_entries(number):
        if number not in chunks:
            document = read(destination / 'chunks' / f'corpus-{number:03d}.vdata')
            require(isinstance(document, dict) and set(document) == {'entries'} and
                    isinstance(document['entries'], dict), 'Invalid lean entry chunk')
            chunks[number] = document['entries']
        return chunks[number]

    form_cells = absence_cells = glossed_cells = 0
    entries_with_forms = entries_with_absences = entries_with_glosses = 0
    for identity in catalogue_ids:
        item = manifest_registry[identity]
        number = chunk_index[identity]
        require(type(number) is int and number >= 0, f'Invalid chunk index: {identity}')
        entries = chunk_entries(number)
        require(identity in entries, f'Lean entry is missing from its chunk: {identity}')
        compact = entries[identity]
        payload = payload_from_compact(identity, compact, required_uses)
        require('reviewSnapshotHash' not in payload,
                f'Lean entry must not reference review evidence: {identity}')
        detail, content = payload.get('detail'), payload.get('content')
        require(isinstance(detail, dict) and detail.get('schemaVersion') == 1 and
                detail.get('entryId') == identity and isinstance(detail.get('cells'), list),
                f'Invalid lean detail: {identity}')
        require(isinstance(content, dict) and content.get('schemaVersion') == 1 and
                content.get('entryId') == identity and
                isinstance(content.get('userLanguage'), str) and
                isinstance(content.get('cells'), dict),
                f'Invalid lean content: {identity}')
        require(build['availableUserLanguages'] == [content['userLanguage']],
                f'Lean content language changed: {identity}')
        candidate_payload = {'detail': detail, 'contents': [content]}
        if 'provenance' in payload:
            require(payload['provenance'] == item['provenance'],
                    f'Lean entry provenance changed: {identity}')
        require(fingerprint(candidate_payload) == item['candidateHash'],
                f'Lean candidate hash changed: {identity}')
        cells, cell_ids = [], []
        for cell in detail['cells']:
            require(isinstance(cell, dict) and isinstance(cell.get('id'), str) and
                    isinstance(cell.get('useId'), str) and cell['useId'] in uses,
                    f'Lean cell reference is missing: {identity}')
            use = uses[cell['useId']]
            require(cell['id'] == cell_id(identity, cell['useId']),
                    f'Lean cell ID is not derived from its use: {identity}')
            require({key: value for key, value in cell.items()
                     if key not in ('id', 'realization')} == use,
                    f'Lean cell context changed: {identity}/{cell["useId"]}')
            realization = cell.get('realization')
            require(isinstance(realization, dict) and
                    realization.get('kind') in ('forms', 'absence'),
                    f'Unknown lean realization: {identity}/{cell["useId"]}')
            if realization['kind'] == 'forms':
                require(set(realization) == {'kind', 'alternatives'} and
                        isinstance(realization['alternatives'], list) and
                        realization['alternatives'] and
                        all(isinstance(value, str) and value.strip()
                            for value in realization['alternatives']) and
                        len(set(realization['alternatives'])) == len(realization['alternatives']),
                        f'Invalid lean forms: {identity}/{cell["useId"]}')
            else:
                require(set(realization) == {'kind'},
                        f'Lean absence cannot carry forms: {identity}/{cell["useId"]}')
            cells.append(cell)
            cell_ids.append(cell['id'])
        require(len(cell_ids) == len(set(cell_ids)), f'Duplicate lean cell IDs: {identity}')
        require(set(content['cells']) == set(cell_ids),
                f'Lean content cells disagree with detail: {identity}')
        entry_has_form = entry_has_absence = entry_has_gloss = False
        for cell in cells:
            meaning = content['cells'][cell['id']]
            require(isinstance(meaning, dict) and set(meaning) in (
                        {'glosses'}, {'glosses', 'absenceExplanation'}) and
                    isinstance(meaning.get('glosses'), list) and
                    all(isinstance(gloss, str) and gloss.strip()
                        for gloss in meaning['glosses']) and
                    len(set(meaning['glosses'])) == len(meaning['glosses']),
                    f'Invalid lean glosses: {identity}/{cell["useId"]}')
            realization = cell['realization']['kind']
            if realization == 'forms':
                require('absenceExplanation' not in meaning,
                        f'Lean forms cannot carry an absence explanation: {identity}/{cell["useId"]}')
                form_cells += 1
                entry_has_form = True
            else:
                require(isinstance(meaning.get('absenceExplanation'), str) and
                        meaning['absenceExplanation'].strip(),
                        f'Lean absence requires an explanation: {identity}/{cell["useId"]}')
                absence_cells += 1
                entry_has_absence = True
            if meaning['glosses']:
                glossed_cells += 1
                entry_has_gloss = True
        entries_with_forms += entry_has_form
        entries_with_absences += entry_has_absence
        entries_with_glosses += entry_has_gloss

    chunked_ids = [identity for entries in chunks.values() for identity in entries]
    require(len(chunked_ids) == len(set(chunked_ids)) == len(catalogue_ids),
            'Lean chunks contain duplicate or unexpected entries')
    require(set(chunked_ids) == set(catalogue_ids),
            'Lean chunks disagree with catalogue identity')

    omitted_reasons = dict(sorted(Counter(item['reason'] for item in omitted).items()))
    actual = {
        'includedEntries': len(catalogue_ids), 'omittedEntries': len(omitted_ids),
        'includedCells': form_cells + absence_cells, 'formCells': form_cells,
        'absenceCells': absence_cells, 'glossedCells': glossed_cells,
        'entriesWithForms': entries_with_forms,
        'entriesWithAbsences': entries_with_absences,
        'entriesWithGlosses': entries_with_glosses,
        'omissionReasons': omitted_reasons,
    }
    require(coverage.get('expectedEntries') == len(identities) and
            coverage.get('expectedCells') == len(identities) * len(required_uses),
            'Lean coverage expected totals changed')
    for key, value in actual.items():
        if key in coverage:
            require(coverage[key] == value, f'Lean coverage changed: {key}')
    if isinstance(manifest.get('coverage'), dict):
        for key, value in actual.items():
            if key in manifest['coverage']:
                require(manifest['coverage'][key] == value,
                        f'Lean manifest coverage changed: {key}')
    require(checkpoint.get('partialDevelopmentData') is True and
            checkpoint.get('releaseAuthorized') is False,
            'Lean checkpoint release status changed')
    require(checkpoint.get('expectedEntries') == len(identities) and
            checkpoint.get('usableEntries') == len(catalogue_ids) and
            checkpoint.get('unresolvedEntries') == len(identities) - len(catalogue_ids),
            'Lean checkpoint counts disagree with the package')
    return {'packaging': packaging, 'entries': len(catalogue_ids),
            'omitted': len(omitted_ids), **actual}


def build_full_manifest(*, inputs=ROOT / 'corpus/production',
                        inventory_path=ROOT / 'corpus/inventory.json',
                        requirements_path=ROOT / 'corpus/requirements.json',
                        preserved_path=PRESERVED_MANIFEST, form_only_path=FORM_ONLY,
                        gap_forms_path=None,
                        path=FULL_MANIFEST):
    """Build one pinned manifest for every inventory entry with displayable content."""
    inputs = Path(inputs).resolve()
    inventory = read(inventory_path)
    requirements = read(requirements_path)
    matches = read(inputs / 'matches.json')
    preserved = preserved_manifest(preserved_path)
    form_only = form_only_manifest(form_only_path)
    require(form_only.get('inventoryHash') == fingerprint(inventory),
            'Form-only manifest inventory changed')
    require(form_only.get('sourceMatchesHash') == fingerprint(matches),
            'Form-only manifest source matches changed')
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    gap_forms = (gap_forms_manifest(gap_forms_path) if gap_forms_path is not None else None)
    if gap_forms is not None:
        require(gap_forms.get('inventoryHash') == fingerprint(inventory),
                'Gap-form manifest inventory changed')
        require(gap_forms.get('sourceMatchesHash') == fingerprint(matches),
                'Gap-form manifest source matches changed')
        require(gap_forms.get('rulesHash') == fingerprint(rules),
                'Gap-form manifest rules changed')
    lexicon = read(inputs / 'lexicon.json')['records']
    if gap_forms is not None:
        _validate_gap_sources(gap_forms, lexicon, form_only)
    records = _apply_reviewed_glosses(_merged_records(lexicon, form_only, gap_forms),
                                      inventory_path)
    pinned = {item['id']: item for item in preserved['entries']}
    registry = {entry['id']: entry for entry in inventory['entries']}
    match_registry = {entry['id']: entry for entry in matches['entries']}
    exclusions_path = Path(inventory_path).parent / 'lean' / 'excluded.json'
    excluded = {}
    if exclusions_path.is_file():
        exclusions = read(exclusions_path)
        require(isinstance(exclusions, dict) and exclusions.get('schemaVersion') == 1 and
                isinstance(exclusions.get('entries'), list), 'Invalid lean exclusions')
        for item in exclusions['entries']:
            require(isinstance(item, dict) and item.get('id') in registry and
                    item.get('lemma') == registry[item['id']]['lemma'] and
                    isinstance(item.get('reason'), str) and item['reason'].strip() and
                    item['id'] not in excluded, 'Invalid lean exclusion entry')
            excluded[item['id']] = item
    unavailable = {item['id']: item for item in form_only.get('unavailable', [])}
    if gap_forms is not None:
        unavailable.update({item['id']: item for item in gap_forms.get('unavailable', [])})
    entries, omitted = [], []
    measured = Counter({key: value for key, value in _coverage([], []).items()
                        if isinstance(value, int)})
    for entry in inventory['entries']:
        identity = entry['id']
        if identity in excluded:
            require(identity not in pinned, f'Cannot exclude preserved entry: {identity}')
            omitted.append(dict(excluded[identity]))
            continue
        record = records.get(identity)
        is_preserved = identity in pinned
        if record is None:
            reason = ('source-gap without displayable forms' if
                      match_registry.get(identity, {}).get('status') == 'source-gap' else
                      unavailable.get(identity, {}).get('reason',
                                                        'source match without form-only record'))
            omitted.append({'id': identity, 'lemma': entry['lemma'], 'reason': reason})
            continue
        require(record.get('lemma') == entry['lemma'], f'Lean inventory identity changed: {identity}')
        try:
            candidate = _candidate(record, requirements, rules, templates,
                                   complete=is_preserved, require_gloss=is_preserved,
                                   allow_missing_gloss=not is_preserved)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            if is_preserved:
                raise
            omitted.append({'id': identity, 'lemma': entry['lemma'],
                            'reason': 'expansion unavailable: ' + str(error)})
            continue
        if not candidate['detail']['cells'] and not record.get('forms_suppressed'):
            omitted.append({'id': identity, 'lemma': entry['lemma'],
                            'reason': 'no displayable forms or established absences'})
            continue
        digest = fingerprint(candidate)
        marker = provenance_marker(record, preserved=is_preserved)
        if is_preserved:
            require(digest == pinned[identity]['candidateHash'],
                    f'Preserved content changed: {identity}')
        status = 'preserved' if is_preserved else 'generated'
        item = {'id': identity, 'lemma': entry['lemma'],
                'candidateHash': digest, 'status': status,
                'provenance': marker}
        short_meaning = _short_meaning(record)
        if short_meaning:
            item['shortMeaning'] = short_meaning
        entries.append(item)
        measured.update({key: value for key, value in _coverage([candidate], []).items()
                         if isinstance(value, int)})
    coverage = {
        'expectedEntries': len(inventory['entries']),
        'expectedCells': len(inventory['entries']) * len(requirements['build']['requiredUses']),
        'preservedEntries': len(pinned),
        'generatedEntries': len(entries) - len(pinned),
        'formOnlyEntries': sum(records[item['id']].get('version') == FORM_ONLY_VERSION
                               for item in entries),
        'gapInferenceEntries': sum(records[item['id']].get('version') == GAP_FORMS_VERSION
                                   for item in entries),
        **measured,
        'omittedEntries': len(omitted),
        'omissionReasons': dict(sorted(Counter(item['reason'] for item in omitted).items())),
    }
    document = {
        'schemaVersion': 1, 'reviewScope': FULL_REVIEW_SCOPE,
        'inventoryHash': fingerprint(inventory),
        'requirementsHash': fingerprint(requirements),
        'sourceMatchesHash': fingerprint(matches),
        'preservedManifestHash': fingerprint(preserved),
        'formOnlyHash': fingerprint(form_only),
        'coverage': coverage, 'entries': entries, 'omitted': omitted,
    }
    if gap_forms is not None:
        document['gapFormsHash'] = fingerprint(gap_forms)
    write(path, document)
    return document


def build_preserved_manifest(identities, *, inputs=ROOT / 'corpus/production',
                             inventory_path=ROOT / 'corpus/inventory.json',
                             requirements_path=ROOT / 'corpus/requirements.json',
                             path=PRESERVED_MANIFEST):
    """Pin reviewed production candidates by stable identity and frequency order."""
    inputs = Path(inputs).resolve()
    inventory = read(inventory_path)
    requirements = read(requirements_path)
    records = {record['entry_id']: record for record in read(inputs / 'lexicon.json')['records']
               if isinstance(record, dict) and isinstance(record.get('entry_id'), str)}
    # Preserved rebuilding sees only production records; other decisions are
    # applied after all full-corpus sources have been merged.
    records = _apply_reviewed_glosses(records, inventory_path, allow_missing=True)
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    selected = set(identities)
    ordered = [entry for entry in inventory['entries'] if entry['id'] in selected]
    require(len(ordered) == len(selected), 'Preserved identity is missing from inventory')
    require([entry['id'] for entry in ordered] == list(identities),
            'Preserved entries must follow inventory frequency order')
    entries = []
    for entry in ordered:
        record = records.get(entry['id'])
        require(record is not None, f'Preserved entry is missing from canonical inputs: {entry["id"]}')
        require(record['lemma'] == entry['lemma'], f'Preserved inventory identity changed: {entry["id"]}')
        candidate = _candidate(record, requirements, rules, templates,
                               complete=True, require_gloss=True)
        entries.append({'id': entry['id'], 'lemma': entry['lemma'],
                        'candidateHash': fingerprint(candidate),
                        'provenance': provenance_marker(record)})
    document = {'schemaVersion': 1, 'inventoryHash': fingerprint(inventory),
                'requirementsHash': fingerprint(requirements), 'entries': entries}
    write(path, document)
    return document


def build_representative_manifest(identities=None, *, inputs=ROOT / 'corpus/production',
                                  inventory_path=ROOT / 'corpus/inventory.json',
                                  requirements_path=ROOT / 'corpus/requirements.json',
                                  path=REPRESENTATIVE_MANIFEST):
    """Generate unpreserved representative candidates from saved source-backed records."""
    inputs = Path(inputs).resolve()
    inventory = read(inventory_path)
    requirements = read(requirements_path)
    records = {record['entry_id']: record for record in read(inputs / 'lexicon.json')['records']
               if isinstance(record, dict) and isinstance(record.get('entry_id'), str)}
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    identities = tuple(identities if identities is not None else REPRESENTATIVE_CASES)
    selected = set(identities)
    ordered = [entry for entry in inventory['entries'] if entry['id'] in selected]
    require(len(ordered) == len(selected), 'Representative identity is missing from inventory')
    entries = []
    for entry in ordered:
        record = records.get(entry['id'])
        require(record is not None, f'Representative entry is missing from canonical inputs: {entry["id"]}')
        require(record['lemma'] == entry['lemma'], f'Representative inventory identity changed: {entry["id"]}')
        candidate = _candidate(record, requirements, rules, templates,
                               complete=False, require_gloss=False,
                               allow_missing_gloss=True)
        require(candidate['detail']['cells'], f'Representative entry has no usable content: {entry["id"]}')
        provenance = record.get('provenance') if isinstance(record.get('provenance'), dict) else {}
        item = {'id': entry['id'], 'lemma': entry['lemma'],
                'candidateHash': fingerprint(candidate),
                'cases': list(REPRESENTATIVE_CASES.get(entry['id'], _selection_cases(record))),
                'provenance': provenance_marker(record, preserved=False)}
        if isinstance(provenance.get('evidence'), str) and provenance['evidence'].strip():
            item['sourceEvidence'] = provenance['evidence']
        short_meaning = _short_meaning(record)
        if short_meaning:
            item['shortMeaning'] = short_meaning
        entries.append(item)
    document = {'schemaVersion': 1, 'inventoryHash': fingerprint(inventory),
                'requirementsHash': fingerprint(requirements),
                'reviewScope': REPRESENTATIVE_REVIEW_SCOPE,
                'entries': entries}
    write(path, document)
    return document


def bundle_lean(inputs, destination, *, manifest_path=PRESERVED_MANIFEST,
                representative_path=None, inventory_path=None, requirements_path=None,
                full_path=None, form_only_path=None, gap_forms_path=None):
    """Build a deterministic bundle, preferring pinned content over generated entries."""
    inputs, destination = Path(inputs).resolve(), Path(destination)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    manifest = preserved_manifest(manifest_path)
    full = full_manifest(full_path) if full_path else None
    representative = (representative_manifest(representative_path)
                      if representative_path and full is None else None)
    inventory, requirements = read(inventory_path), read(requirements_path)
    require(manifest.get('inventoryHash') == fingerprint(inventory),
            'Preserved manifest inventory changed')
    require(manifest.get('requirementsHash') == fingerprint(requirements),
            'Preserved manifest requirements changed')
    require(len(inventory['entries']) == 10291 and
            len({entry['id'] for entry in inventory['entries']}) == 10291,
            'Expected complete pinned inventory')
    require(len(requirements['build']['requiredUses']) == 279,
            'Expected 279 independent required uses')
    require(inventory['entries'] == sorted(inventory['entries'],
            key=lambda entry: (-entry['count'], entry['lemma'])),
            'Inventory frequency order changed')
    matches = read(inputs / 'matches.json')
    form_only = gap_forms = None
    if full is not None:
        require(full.get('inventoryHash') == fingerprint(inventory),
                'Full manifest inventory changed')
        require(full.get('requirementsHash') == fingerprint(requirements),
                'Full manifest requirements changed')
        require(full.get('sourceMatchesHash') == fingerprint(matches),
                'Full manifest source matches changed')
        require(full.get('preservedManifestHash') == fingerprint(manifest),
                'Full manifest preservation changed')
        form_only = form_only_manifest(form_only_path or FORM_ONLY)
        require(full.get('formOnlyHash') == fingerprint(form_only),
                'Full manifest source forms changed')
        require(form_only.get('inventoryHash') == fingerprint(inventory) and
                form_only.get('sourceMatchesHash') == fingerprint(matches),
                'Form-only manifest dependencies changed')
        if 'gapFormsHash' in full:
            require(gap_forms_path is not None,
                    'Full manifest references gap forms but no gap-form path was supplied')
            gap_forms = gap_forms_manifest(gap_forms_path)
            require(full.get('gapFormsHash') == fingerprint(gap_forms),
                    'Full manifest inferred gap forms changed')
            require(gap_forms.get('inventoryHash') == fingerprint(inventory) and
                    gap_forms.get('sourceMatchesHash') == fingerprint(matches),
                    'Gap-form manifest dependencies changed')
        elif gap_forms_path is not None:
            require(False, 'Full manifest does not reference the supplied gap forms')
    elif representative is not None:
        require(representative.get('inventoryHash') == fingerprint(inventory),
                'Representative manifest inventory changed')
        require(representative.get('requirementsHash') == fingerprint(requirements),
                'Representative manifest requirements changed')

    target = destination.resolve()
    protected = (inputs, ROOT / 'corpus/inventory.json', inventory_path.resolve(),
                 requirements_path.resolve(), Path(manifest_path).resolve(),
                 ROOT / 'src/linguistic/contracts.ts')
    if representative_path:
        protected += (Path(representative_path).resolve(),)
    if full_path:
        protected += (Path(full_path).resolve(),)
    if form_only_path:
        protected += (Path(form_only_path).resolve(),)
    if gap_forms_path:
        protected += (Path(gap_forms_path).resolve(),)
    require(not any(target == path.resolve() or target in path.resolve().parents or
                    path.resolve() in target.parents for path in protected),
            'Lean bundle destination overlaps canonical inputs')

    lexicon_records = read(inputs / 'lexicon.json')['records']
    if gap_forms is not None:
        _validate_gap_sources(gap_forms, lexicon_records, form_only)
    lexicon = _apply_reviewed_glosses(_merged_records(lexicon_records, form_only, gap_forms),
                                      inventory_path)
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    registry = {entry['id']: entry for entry in inventory['entries']}
    preserved = {item['id']: item for item in manifest['entries']}
    require([entry['id'] for entry in inventory['entries'] if entry['id'] in preserved] ==
            [item['id'] for item in manifest['entries']],
            'Preserved entries must follow inventory frequency order')

    if full is not None:
        selected = {item['id']: item for item in full['entries']}
        require([entry['id'] for entry in inventory['entries'] if entry['id'] in selected] ==
                [item['id'] for item in full['entries']],
                'Full entries must follow inventory frequency order')
        omitted_ids = {item['id'] for item in full['omitted']}
        require(not (set(selected) & omitted_ids), 'Included and omitted identities overlap')
        provenance = {identity: item['provenance'] for identity, item in selected.items()}
        packaging = FORM_ONLY_PACKAGING
        coverage = dict(full['coverage'])
    else:
        generated = {item['id']: item for item in representative['entries']} if representative else {}
        for identity, item in generated.items():
            require(identity in registry, f'Representative identity is missing from inventory: {identity}')
            require(registry[identity]['lemma'] == item['lemma'],
                    f'Representative inventory identity changed: {identity}')
        selected = {**generated, **preserved}
        provenance = {}
        packaging = 'lean-representative' if representative is not None else 'lean-preserved'
        coverage = {'expectedEntries': len(inventory['entries']),
                    'expectedCells': len(inventory['entries']) * len(requirements['build']['requiredUses'])}
    package_entries = ([item for item in full['entries']] if full is not None else
                       [{**selected[entry['id']], 'id': entry['id'], 'lemma': entry['lemma'],
                         'status': 'preserved' if entry['id'] in preserved else 'generated'}
                        for entry in inventory['entries'] if entry['id'] in selected])

    def validated():
        for item in package_entries:
            identity = item['id']
            entry = registry[identity]
            role = item['status']
            complete = require_gloss = role == 'preserved'
            record = lexicon.get(identity)
            require(record is not None, f'Lean entry is missing from canonical inputs: {identity}')
            require(entry['lemma'] == item['lemma'] == record.get('lemma'),
                    f'Lean inventory identity changed: {identity}')
            candidate = _candidate(record, requirements, rules, templates,
                                   complete=complete, require_gloss=require_gloss,
                                   allow_missing_gloss=not complete)
            digest = fingerprint(candidate)
            if 'candidateHash' in item:
                message = ('Preserved content changed' if role == 'preserved'
                           else 'Generated content changed')
                require(digest == item['candidateHash'], f'{message}: {identity}')
            marker = provenance_marker(record, preserved=complete)
            require(marker == item['provenance'] if 'provenance' in item else
                    marker == provenance.get(identity, marker), f'Lean provenance changed: {identity}')
            require(candidate['detail']['cells'] or record.get('forms_suppressed'),
                    f'Lean entry has no usable content: {identity}')
            provenance[identity] = marker
            yield ({'id': identity, 'lemma': entry['lemma'], 'candidateHash': digest,
                    'inputs': {}, 'usable': True, 'status': role}, candidate)

    hashes = [item['candidateHash'] for item in package_entries]
    meanings = {item['id']: _short_meaning(lexicon[item['id']])
                for item in package_entries
                if isinstance(lexicon.get(item['id']), dict)}
    meanings = {identity: meaning for identity, meaning in meanings.items() if meaning}
    preserved_count = sum(item['status'] == 'preserved' for item in package_entries)
    generated_count = len(package_entries) - preserved_count
    build = {**requirements['build'],
             'contentVersion': 'production-lean-' + fingerprint(hashes)[:12]}
    report = {'schemaVersion': 1, 'packaging': packaging,
              'partialDevelopmentData': True, 'releaseAuthorized': False,
              'reviewScope': ((full or representative or {}).get('reviewScope') or
                              'Preserved content only.'),
              'inventoryHash': fingerprint(inventory),
              'requirementsHash': fingerprint(requirements),
              'preservationManifestHash': fingerprint(manifest),
              'expectedEntries': len(inventory['entries']),
              'preservedEntries': preserved_count,
              'generatedEntries': generated_count,
              'usableEntries': len(package_entries),
              'unresolvedEntries': len(inventory['entries']) - len(package_entries),
              'coverage': coverage}
    if representative is not None:
        report['representativeManifestHash'] = fingerprint(representative)
    if full is not None:
        report['fullManifestHash'] = fingerprint(full)
        report['formOnlyManifestHash'] = fingerprint(form_only)
        if gap_forms is not None:
            report['gapFormManifestHash'] = fingerprint(gap_forms)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.lean-', dir=destination.parent))
    try:
        catalogue = _write_bundle(staging, build, validated(), report,
                                  provenance=provenance, meanings=meanings)
        package_manifest = {
            'schemaVersion': 1,
            'packaging': packaging,
            'inventoryHash': report['inventoryHash'],
            'requirementsHash': report['requirementsHash'],
            'preservationManifestHash': report['preservationManifestHash'],
            'preservedEntries': preserved_count,
            'generatedEntries': generated_count,
            'reviewScope': report['reviewScope'],
            'coverage': coverage,
            'entries': [{'id': item['id'], 'candidateHash': item['candidateHash'],
                         'status': item['status'], 'provenance': provenance[item['id']]}
                        for item in package_entries],
        }
        if representative is not None:
            package_manifest['representativeManifestHash'] = report['representativeManifestHash']
        if full is not None:
            package_manifest['fullManifestHash'] = report['fullManifestHash']
            package_manifest['formOnlyManifestHash'] = report['formOnlyManifestHash']
            if gap_forms is not None:
                package_manifest['gapFormManifestHash'] = report['gapFormManifestHash']
            package_manifest['omittedEntries'] = full['omitted']
        write(staging / 'manifest.json', package_manifest)
        write(staging / 'coverage.json', {
            'schemaVersion': 1, 'packaging': packaging,
            'expectedEntries': len(inventory['entries']),
            'expectedCells': len(inventory['entries']) * len(requirements['build']['requiredUses']),
            **coverage,
            'omitted': full['omitted'] if full is not None else [],
        })
        validate_lean_bundle(staging, inventory_path=inventory_path,
                             requirements_path=requirements_path)
        backup = None
        if destination.exists():
            backup = Path(tempfile.mkdtemp(prefix='.lean-old-', dir=destination.parent))
            backup.rmdir()
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except BaseException:
            if backup is not None and backup.exists() and not destination.exists():
                os.replace(backup, destination)
            raise
        if backup is not None and backup.exists():
            shutil.rmtree(backup)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return catalogue


def bundle_preserved(inputs, destination, *, manifest_path=PRESERVED_MANIFEST,
                     inventory_path=None, requirements_path=None):
    """Compatibility wrapper for bundles containing only pinned preserved entries."""
    return bundle_lean(inputs, destination, manifest_path=manifest_path,
                       representative_path=None, inventory_path=inventory_path,
                       requirements_path=requirements_path)


if __name__ == '__main__':
    document = build_representative_manifest()
    print(f'Wrote {len(document["entries"])} representative entries to {REPRESENTATIVE_MANIFEST}.')
