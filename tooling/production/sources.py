"""Pin local source bytes and reproduce inventory matching without linguistic inference.

Run ``python3 -m tooling.production.sources`` from app/. No downloads or models.
"""
import hashlib
from pathlib import Path
import tarfile

from tooling.corpus.common import fingerprint, read, require, write

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = Path('corpus/sources/conjugate-esp/upstream')
DEFINITIONS = UPSTREAM / 'src/data/definitions.json'


def file_identity(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return {'path': str(path.relative_to(ROOT)), 'bytes': path.stat().st_size,
            'sha256': digest.hexdigest()}


def load_definitions(root=ROOT):
    return read(Path(root) / DEFINITIONS)


def match_inventory(inventory, definitions):
    """Exact Unicode lemma membership only; never strip -se or infer base forms."""
    rows = []
    for rank, entry in enumerate(inventory['entries'], 1):
        matched = entry['lemma'] in definitions
        rows.append({**entry, 'rank': rank,
                     'status': 'exact-match' if matched else 'source-gap',
                     'sourceId': 'conjugate-esp-2.4.0',
                     'sourceKey': entry['lemma'] if matched else None,
                     'definition': definitions.get(entry['lemma'])})
    matched = sum(row['status'] == 'exact-match' for row in rows)
    return {'schemaVersion': 1, 'inventoryFingerprint': fingerprint(inventory),
            'matchingPolicy': 'Exact case-sensitive Unicode lemma key; no normalization, pronominal stripping, or inference. Match is not linguistic approval.',
            'summary': {'inventory': len(rows), 'exactMatches': matched,
                        'sourceGaps': len(rows) - matched,
                        'quarantined': len(inventory['quarantine'])},
            'entries': rows, 'quarantine': inventory['quarantine']}


def pin_sources(root=ROOT):
    root = Path(root)
    upstream = root / UPSTREAM
    files = [file_identity(p) for p in sorted(upstream.rglob('*'))
             if p.is_file() and not {'.git', 'node_modules', 'dist'} & set(p.relative_to(upstream).parts)]
    return {'schemaVersion': 1, 'sources': [
        {'id': 'conjugate-esp-2.4.0', 'version': read(upstream / 'package.json')['version'],
         'url': 'https://github.com/jirimracek/conjugate-esp',
         'license': 'MIT', 'attribution': 'Jiri Mracek; Automation Controls & Engineering, Colorado LLC',
         'notice': 'notices/conjugate-esp-MIT.txt', 'files': files,
         'contentFingerprint': fingerprint(files),
         'excludedDirectories': ['.git', 'node_modules', 'dist'],
         'versionIdentity': 'Package version plus exact file hashes; local upstream has no independent git checkout.'},
        {'id': 'freedict-spa-eng-0.3.1', 'version': '0.3.1',
         'url': 'https://download.freedict.org/dictionaries/spa-eng/0.3.1/freedict-spa-eng-0.3.1.src.tar.xz',
         'license': 'GPL-2.0-or-later',
         'attribution': 'FreeDict, various authors 1999–2019; generated from Ergane; contributor details retained in TEI header.',
         'notice': 'notices/freedict-COPYING.txt', 'header': 'notices/freedict-tei-header.xml',
         'archive': file_identity(root / 'corpus/lexicon/sources/freedict-spa-eng-0.3.1.src.tar.xz')},
        {'id': 'kaikki-Spanish-local', 'version': None,
         'url': 'https://kaikki.org/dictionary/Spanish/',
         'license': 'CC-BY-SA-4.0 and GFDL (Wiktionary text; entry-specific exceptions may apply)',
         'attribution': 'English Wiktionary contributors; extraction by Tatu Ylonen / Wiktextract, distributed by kaikki.org.',
         'notice': 'notices/ATTRIBUTION.md',
         'versionIdentity': 'Exact archive SHA-256. Original download date, dump revision and extractor revision were not retained; current website snapshot cannot identify these local bytes.',
         'archive': file_identity(root / 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz')},
        {'id': 'corpes-inventory', **read(root / 'corpus/inventory.json')['source'],
         'license': 'CC-BY-SA-4.0', 'attribution': 'Real Academia Española and ASALE, CORPES XXI frequency dictionary',
         'inventory': file_identity(root / 'corpus/inventory.json')}]}


def main():
    inventory = read(ROOT / 'corpus/inventory.json')
    matches = match_inventory(inventory, load_definitions())
    require(matches['summary'] == {'inventory': 10291, 'exactMatches': 7073,
                                  'sourceGaps': 3218, 'quarantined': 108},
            'Pinned inventory/source match counts changed')
    destination = ROOT / 'corpus/production'
    write(destination / 'matches.json', matches)
    write(destination / 'sources.json', pin_sources())
    notices = destination / 'notices'
    notices.mkdir(parents=True, exist_ok=True)
    (notices / 'conjugate-esp-MIT.txt').write_bytes((ROOT / UPSTREAM / 'LICENSE').read_bytes())
    with tarfile.open(ROOT / 'corpus/lexicon/sources/freedict-spa-eng-0.3.1.src.tar.xz') as archive:
        (notices / 'freedict-COPYING.txt').write_bytes(archive.extractfile('spa-eng/COPYING').read())
        tei = archive.extractfile('spa-eng/spa-eng.tei').read().decode()
        (notices / 'freedict-tei-header.xml').write_text(tei[:tei.index('</teiHeader>') + len('</teiHeader>')] + '\n')
    print(matches['summary'])


if __name__ == '__main__':
    main()
