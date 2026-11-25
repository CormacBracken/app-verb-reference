"""Lean offline packaging from preserved entries; no per-entry review gate."""
from pathlib import Path
import os
import shutil
import tempfile

from tooling.benchmark.runner import mechanical
from tooling.corpus.common import fingerprint, read, require, write
from tooling.corpus.validation import validate_candidate
from tooling.production.runner import ROOT, _write_bundle, expand_production_entry

PRESERVED_MANIFEST = ROOT / 'corpus/lean/preserved.json'


def provenance_marker(record):
    """Keep a compact internal source-versus-generated marker on the entry."""
    provenance = record.get('provenance')
    provenance = provenance if isinstance(provenance, dict) else {}
    kind = provenance.get('kind') if isinstance(provenance.get('kind'), str) else 'generated'
    marker = {
        'kind': kind,
        'origin': 'source' if kind.startswith('source_attested') else 'generated',
        'inferred': 'inference' in kind or bool(provenance.get('inferences')),
        'preserved': True,
    }
    if isinstance(provenance.get('source_id'), str):
        marker['sourceId'] = provenance['source_id']
    if isinstance(provenance.get('source_version'), str):
        marker['sourceVersion'] = provenance['source_version']
    return marker


def preserved_manifest(path=PRESERVED_MANIFEST):
    manifest = read(path)
    require(isinstance(manifest, dict) and manifest.get('schemaVersion') == 1,
            'Invalid lean preservation manifest')
    entries = manifest.get('entries')
    require(isinstance(entries, list) and entries, 'Lean preservation manifest has no entries')
    identities = []
    for item in entries:
        require(isinstance(item, dict) and isinstance(item.get('id'), str) and
                isinstance(item.get('lemma'), str) and
                isinstance(item.get('candidateHash'), str) and
                isinstance(item.get('provenance'), dict),
                'Invalid lean preservation entry')
        marker = item['provenance']
        require(marker.get('origin') in ('source', 'generated') and marker.get('preserved') is True,
                'Invalid lean entry provenance')
        identities.append(item['id'])
    require(len(identities) == len(set(identities)), 'Duplicate lean preservation identity')
    return manifest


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
        candidate = expand_production_entry(record, requirements, rules, templates)['candidate']
        require(not mechanical(entry, candidate, requirements['build']['requiredUses']),
                f'Preserved candidate failed mechanical checks: {entry["id"]}')
        require(not validate_candidate(entry, candidate, requirements['build']['requiredUses']),
                f'Preserved candidate is invalid: {entry["id"]}')
        entries.append({'id': entry['id'], 'lemma': entry['lemma'],
                        'candidateHash': fingerprint(candidate),
                        'provenance': provenance_marker(record)})
    document = {'schemaVersion': 1, 'inventoryHash': fingerprint(inventory),
                'requirementsHash': fingerprint(requirements), 'entries': entries}
    write(path, document)
    return document


def bundle_preserved(inputs, destination, *, manifest_path=PRESERVED_MANIFEST,
                     inventory_path=None, requirements_path=None):
    """Build a deterministic offline bundle from pinned preserved candidates."""
    inputs, destination = Path(inputs).resolve(), Path(destination)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    manifest = preserved_manifest(manifest_path)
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

    target = destination.resolve()
    protected = (inputs, ROOT / 'corpus/inventory.json', inventory_path.resolve(),
                 requirements_path.resolve(), Path(manifest_path).resolve(),
                 ROOT / 'src/linguistic/contracts.ts')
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
    identities = [item['id'] for item in manifest['entries']]
    ordered = [entry['id'] for entry in inventory['entries'] if entry['id'] in set(identities)]
    require(ordered == identities,
            'Preserved entries must follow inventory frequency order')

    validated, provenance = [], {}
    for item in manifest['entries']:
        identity = item['id']
        entry = registry.get(identity)
        record = lexicon.get(identity)
        require(entry is not None and record is not None,
                f'Preserved entry is missing from canonical inputs: {identity}')
        require(entry['lemma'] == item['lemma'] == record.get('lemma'),
                f'Preserved inventory identity changed: {identity}')
        candidate = expand_production_entry(record, requirements, rules, templates)['candidate']
        digest = fingerprint(candidate)
        require(digest == item['candidateHash'],
                f'Preserved content changed: {identity}')
        errors = mechanical(entry, candidate, requirements['build']['requiredUses'])
        require(not errors, f'Preserved candidate failed mechanical checks: {identity}: {errors[:1]}')
        invalid = validate_candidate(entry, candidate, requirements['build']['requiredUses'])
        require(not invalid, f'Preserved candidate is invalid: {identity}: {invalid[:1]}')
        marker = provenance_marker(record)
        require(marker == item['provenance'], f'Preserved provenance changed: {identity}')
        row = {'id': identity, 'lemma': entry['lemma'], 'candidateHash': digest,
               'inputs': {}, 'usable': True, 'status': 'preserved'}
        validated.append((row, candidate))
        provenance[identity] = marker

    build = {**requirements['build'],
             'contentVersion': 'production-preserved-' +
                               fingerprint([row['candidateHash'] for row, _ in validated])[:12]}
    report = {'schemaVersion': 1, 'packaging': 'lean-preserved',
              'partialDevelopmentData': True, 'releaseAuthorized': False,
              'inventoryHash': fingerprint(inventory),
              'requirementsHash': fingerprint(requirements),
              'preservationManifestHash': fingerprint(manifest),
              'expectedEntries': len(inventory['entries']),
              'usableEntries': len(validated),
              'unresolvedEntries': len(inventory['entries']) - len(validated)}
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.lean-', dir=destination.parent))
    try:
        catalogue = _write_bundle(staging, build, validated, report, provenance=provenance)
        write(staging / 'manifest.json', {
            'schemaVersion': 1,
            'packaging': 'lean-preserved',
            'inventoryHash': report['inventoryHash'],
            'requirementsHash': report['requirementsHash'],
            'preservationManifestHash': report['preservationManifestHash'],
            'preservedEntries': len(validated),
            'entries': [{'id': row['id'], 'candidateHash': row['candidateHash'],
                         'provenance': provenance[row['id']]} for row, _ in validated],
        })
        os.replace(staging, destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return catalogue
