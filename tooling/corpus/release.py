"""Deterministic packaging from saved content and review artifacts, without model calls."""
from pathlib import Path
from .common import canonical, fingerprint, require, write
from .source import validate_inventory
from .inventory import build_definition, english_text, requirements_hash
from .reviews import acceptance, review_index


def assemble(inventory, candidates, ledger):
    validate_inventory(inventory)
    expected = {e['id'] for e in inventory['entries']}
    require(set(candidates) <= expected, 'Unexpected candidate entry')
    omitted = sorted(expected - set(candidates))
    if omitted:
        require(any(o['approvedBy'] == 'Cormac Bracken' and isinstance(o['rationale'], str) and o['rationale'].strip()
                    and o['inventoryHash'] == fingerprint(inventory) and sorted(o['entryIds']) == omitted
                    and not o['revoked'] for o in ledger['omissions']), 'Reduced coverage needs explicit maintainer approval')
    reports, catalogue, files = {}, [], {}
    index = review_index(ledger)
    for entry in inventory['entries']:
        if entry['id'] not in candidates:
            continue
        candidate = candidates[entry['id']]
        report = acceptance(entry, candidate, ledger, index)
        reports[entry['id']] = report
        require(report['accepted'], f"Unaccepted entry: {entry['id']}")
        catalogue.append({'id': entry['id'], 'infinitive': entry['lemma'],
                          'source': {'snapshot': inventory['source']['sha256'], 'lemma': entry['lemma']}})
        files[f"entries/{entry['id'].replace(':', '-')}.json"] = candidate
    build = build_definition()
    build['contentVersion'] = 'corpus-' + fingerprint(candidates)[:16]
    text = english_text()
    require(all(c['headingKey'] in text for c in build['categories']), 'Missing English grammatical headings')
    files.update({'build.json': build, 'catalogue.json': catalogue, 'text-en.json': text})
    hashes = {name: fingerprint(value) for name, value in sorted(files.items())}
    manifest = {'schemaVersion': 1, 'contentVersion': build['contentVersion'],
                'sourceHash': inventory['source']['sha256'], 'inventoryHash': fingerprint(inventory),
                'requirementsHash': requirements_hash(), 'buildDefinitionHash': fingerprint(build_definition()), 'ledgerHash': fingerprint(ledger),
                'availableUserLanguages': ['en'], 'files': hashes}
    files['manifest.json'] = manifest
    audit = {'schemaVersion': 1, 'releaseHash': fingerprint(manifest), 'omittedEntryIds': omitted,
             'entries': reports, 'source': inventory['source'], 'ledgerHash': fingerprint(ledger)}
    return files, audit


def package(inventory, candidates, ledger, destination, audit_path):
    files, audit = assemble(inventory, candidates, ledger)
    destination = Path(destination)
    require(not destination.exists(), 'Use a new output directory; never mix releases')
    destination.mkdir(parents=True)
    for name, value in files.items():
        write(destination / name, value)
    write(audit_path, audit)
    verify(inventory, candidates, ledger, destination)
    return audit


def verify(inventory, candidates, ledger, destination):
    expected, _ = assemble(inventory, candidates, ledger)
    destination = Path(destination)
    actual_names = {p.relative_to(destination).as_posix() for p in destination.rglob('*') if p.is_file()}
    require(actual_names == set(expected), 'Assembled files missing/extra')
    for name, value in expected.items():
        require((destination / name).read_bytes() == canonical(value), f'Assembled artifact changed: {name}')
