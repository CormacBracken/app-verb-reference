"""Lean offline packaging from preserved and generated entries; no review gate."""
from pathlib import Path
import os
import shutil
import tempfile

from tooling.benchmark.runner import mechanical
from tooling.corpus.common import fingerprint, read, require, write
from tooling.corpus.validation import validate_candidate
from tooling.production.partial import expand_generated_entry
from tooling.production.runner import ROOT, _write_bundle, expand_production_entry

PRESERVED_MANIFEST = ROOT / 'corpus/lean/preserved.json'
REPRESENTATIVE_MANIFEST = ROOT / 'corpus/lean/representative.json'
REPRESENTATIVE_REVIEW_SCOPE = ('Representative generation and lookup only; not a full '
                               'linguistic review or release authorization.')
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


def _candidate(record, requirements, rules, templates, *, complete, require_gloss,
               allow_missing_gloss=False):
    expand = expand_generated_entry if allow_missing_gloss else expand_production_entry
    result = expand(record, requirements, rules, templates)
    candidate = result['candidate']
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
    meanings = [sense.get('meaning') for sense in record.get('senses', [])
                if isinstance(sense, dict) and isinstance(sense.get('meaning'), str) and
                sense['meaning'].strip()]
    return '; '.join(dict.fromkeys(meanings))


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
                representative_path=None, inventory_path=None, requirements_path=None):
    """Build a deterministic bundle, preferring pinned content over generated entries."""
    inputs, destination = Path(inputs).resolve(), Path(destination)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    manifest = preserved_manifest(manifest_path)
    representative = representative_manifest(representative_path) if representative_path else None
    inventory, requirements = read(inventory_path), read(requirements_path)
    require(manifest.get('inventoryHash') == fingerprint(inventory),
            'Preserved manifest inventory changed')
    require(manifest.get('requirementsHash') == fingerprint(requirements),
            'Preserved manifest requirements changed')
    if representative is not None:
        require(representative.get('inventoryHash') == fingerprint(inventory),
                'Representative manifest inventory changed')
        require(representative.get('requirementsHash') == fingerprint(requirements),
                'Representative manifest requirements changed')
    require(len(inventory['entries']) == 10291 and
            len({entry['id'] for entry in inventory['entries']}) == 10291,
            'Expected complete pinned inventory')
    require(len(requirements['build']['requiredUses']) == 279,
            'Expected 279 independent required uses')
    require(inventory['entries'] == sorted(inventory['entries'],
            key=lambda entry: (-entry['count'], entry['lemma'])),
            'Inventory frequency order changed')

    target = destination.resolve()
    protected = (inputs, ROOT / 'corpus/inventory.json', inventory_path.resolve(),
                 requirements_path.resolve(), Path(manifest_path).resolve(),
                 ROOT / 'src/linguistic/contracts.ts')
    if representative_path:
        protected += (Path(representative_path).resolve(),)
    require(not any(target == path.resolve() or target in path.resolve().parents or
                    path.resolve() in target.parents for path in protected),
            'Lean bundle destination overlaps canonical inputs')

    records = read(inputs / 'lexicon.json')['records']
    lexicon = {}
    for record in records:
        identity = record.get('entry_id') if isinstance(record, dict) else None
        if identity is not None:
            require(identity not in lexicon, 'Duplicate lexical identity')
            lexicon[identity] = record
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    registry = {entry['id']: entry for entry in inventory['entries']}
    preserved = {item['id']: item for item in manifest['entries']}
    generated = {item['id']: item for item in representative['entries']} if representative else {}
    require([entry['id'] for entry in inventory['entries'] if entry['id'] in preserved] ==
            [item['id'] for item in manifest['entries']],
            'Preserved entries must follow inventory frequency order')
    for identity, item in generated.items():
        require(identity in registry, f'Representative identity is missing from inventory: {identity}')
        require(registry[identity]['lemma'] == item['lemma'],
                f'Representative inventory identity changed: {identity}')

    validated, provenance = [], {}
    preserved_count = generated_count = 0
    for entry in inventory['entries']:
        identity = entry['id']
        if identity in preserved:
            item = preserved[identity]
            role, complete, require_gloss = 'preserved', True, True
        elif identity in generated:
            item = generated[identity]
            role, complete, require_gloss = 'generated', False, False
        else:
            continue
        record = lexicon.get(identity)
        require(record is not None, f'Lean entry is missing from canonical inputs: {identity}')
        require(entry['lemma'] == item['lemma'] == record.get('lemma'),
                f'Lean inventory identity changed: {identity}')
        candidate = _candidate(record, requirements, rules, templates,
                               complete=complete, require_gloss=require_gloss,
                               allow_missing_gloss=role == 'generated')
        digest = fingerprint(candidate)
        message = 'Preserved content changed' if role == 'preserved' else 'Generated content changed'
        require(digest == item['candidateHash'], f'{message}: {identity}')
        marker = provenance_marker(record, preserved=role == 'preserved')
        require(marker == item['provenance'], f'Lean provenance changed: {identity}')
        if role == 'generated':
            require(candidate['detail']['cells'], f'Generated entry has no usable content: {identity}')
            generated_count += 1
        else:
            preserved_count += 1
        row = {'id': identity, 'lemma': entry['lemma'], 'candidateHash': digest,
               'inputs': {}, 'usable': True, 'status': role}
        validated.append((row, candidate))
        provenance[identity] = marker

    packaging = 'lean-representative' if representative is not None else 'lean-preserved'
    build = {**requirements['build'],
             'contentVersion': 'production-lean-' +
                               fingerprint([row['candidateHash'] for row, _ in validated])[:12]}
    report = {'schemaVersion': 1, 'packaging': packaging,
              'partialDevelopmentData': True, 'releaseAuthorized': False,
              'reviewScope': (representative or {}).get('reviewScope', 'Preserved content only.'),
              'inventoryHash': fingerprint(inventory),
              'requirementsHash': fingerprint(requirements),
              'preservationManifestHash': fingerprint(manifest),
              'expectedEntries': len(inventory['entries']),
              'preservedEntries': preserved_count,
              'generatedEntries': generated_count,
              'usableEntries': len(validated),
              'unresolvedEntries': len(inventory['entries']) - len(validated)}
    if representative is not None:
        report['representativeManifestHash'] = fingerprint(representative)
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.lean-', dir=destination.parent))
    try:
        catalogue = _write_bundle(staging, build, validated, report, provenance=provenance)
        package_manifest = {
            'schemaVersion': 1,
            'packaging': packaging,
            'inventoryHash': report['inventoryHash'],
            'requirementsHash': report['requirementsHash'],
            'preservationManifestHash': report['preservationManifestHash'],
            'preservedEntries': preserved_count,
            'generatedEntries': generated_count,
            'reviewScope': report['reviewScope'],
            'entries': [{'id': row['id'], 'candidateHash': row['candidateHash'],
                         'status': row['status'], 'provenance': provenance[row['id']]}
                        for row, _ in validated],
        }
        if representative is not None:
            package_manifest['representativeManifestHash'] = report['representativeManifestHash']
        write(staging / 'manifest.json', package_manifest)
        os.replace(staging, destination)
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
