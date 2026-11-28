"""Shared offline expansion and bundle serialization; no review gate or provider calls."""
from pathlib import Path
import inspect
import os
import tempfile

from tooling.benchmark.expand import expand_entry
from tooling.benchmark.runner import input_units as benchmark_input_units
from tooling.corpus.common import canonical, fingerprint, write
from tooling.production.compact import encode_entry

ROOT = Path(__file__).resolve().parents[2]


TECHNICAL_ATTEMPTS = 3


def boundary(operation, path, action):
    """Retry only failed local I/O, never expansion or linguistic judgments."""
    for attempt in range(1, TECHNICAL_ATTEMPTS + 1):
        try:
            return action()
        except OSError as error:
            if attempt == TECHNICAL_ATTEMPTS:
                raise OSError(f'{operation} {path}: exhausted {attempt} attempts: {error}') from error


def atomic_write(path, value):
    """Publish complete canonical bytes, then durably commit the directory entry."""
    path = Path(path)
    def save():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.' + path.name,
                                             suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(canonical(value))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return boundary('write', path, save)


def input_units(record, rules, templates, requirements):
    """Bind restricted meaning expansion without invalidating earlier lexical work."""
    units = benchmark_input_units(record, rules, templates, requirements)
    if record['lemma'] == 'llover':
        units['shared:production-expansion'] = fingerprint(inspect.getsource(expand_production_entry))
        units['lexical:' + record['entry_id']] = fingerprint({'record': record, 'contextHashes':
            {unit: digest for unit, digest in units.items() if unit.startswith('shared:')}})
    return units


def expand_production_entry(record, requirements, rules, templates):
    """Keep llover's personal meaning restriction visible beside each personal use."""
    result = expand_entry(record, requirements, rules, templates)
    if record['lemma'] == 'llover':
        explanation = record.get('personal_usage', {}).get('explanation')
        if explanation:
            candidate = result['candidate']
            meanings = candidate['contents'][0]['cells']
            for cell in candidate['detail']['cells']:
                if cell.get('subjectId') and cell['realization']['kind'] == 'forms':
                    content = meanings[cell['id']]
                    content['glosses'] = [gloss + ' (' + explanation + ')' for gloss in content['glosses']]
    return result


def _write_bundle(destination, build, validated, report, provenance=None, meanings=None):
    """Write a small runtime bundle plus chunked on-demand entry assets.

    Metro never sees the corpus as JavaScript modules: it only registers compact
    data assets. Each asset stays well below JavaScript's string limit and the
    app decodes one selected entry without loading the whole corpus into memory.
    """
    import json

    chunk_limit = 2_000_000
    write(destination / 'build.json', build)
    catalogue, chunk_index = [], {}
    chunks = []
    current, current_bytes = {}, 0

    def flush():
        nonlocal current, current_bytes
        if not current:
            return
        name = f'corpus-{len(chunks):03d}.vdata'
        write(destination / 'chunks' / name, {'entries': current})
        chunks.append(name)
        current, current_bytes = {}, 0

    for row, candidate in validated:
        identity = row['id']
        compact = encode_entry(candidate, build['requiredUses'],
                               (provenance or {}).get(identity))
        encoded = canonical({'entries': {identity: compact}})
        if current and current_bytes + len(encoded) > chunk_limit:
            flush()
        chunk_index[identity] = len(chunks)
        current[identity] = compact
        current_bytes += len(encoded)
        item = {'id': identity, 'infinitive': row['lemma'],
                'source': {'snapshot': report['inventoryHash'], 'lemma': row['lemma']}}
        if meanings and meanings.get(identity):
            item['shortMeaning'] = meanings[identity]
        catalogue.append(item)
    flush()

    write(destination / 'catalogue.json', catalogue)
    write(destination / 'chunkIndex.json', chunk_index)
    (destination / 'chunkModules.js').write_text(
        'export const chunkModules = [\n' +
        '\n'.join("  require('./chunks/" + name + "')," for name in chunks) +
        '\n];\n')
    (destination / 'chunkModules.d.ts').write_text(
        'export const chunkModules: readonly number[];\n')
    write(destination / 'checkpoint.json', {k: report[k] for k in ('partialDevelopmentData', 'releaseAuthorized', 'expectedEntries', 'usableEntries', 'unresolvedEntries')})
    (destination / 'metadata.js').write_text("import build from './build.json' with { type: 'json' };\nimport catalogue from './catalogue.json' with { type: 'json' };\nexport { build, catalogue };\n")
    (destination / 'metadata.d.ts').write_text("import type { BuildDefinition, CatalogueEntry } from '../contracts.ts';\nexport const build: BuildDefinition;\nexport const catalogue: readonly CatalogueEntry[];\n")
    return catalogue
