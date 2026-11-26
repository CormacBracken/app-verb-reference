"""Shared offline expansion and bundle serialization; no review gate or provider calls."""
from pathlib import Path
import inspect
import os
import tempfile

from tooling.benchmark.expand import expand_entry
from tooling.benchmark.runner import input_units as benchmark_input_units
from tooling.corpus.common import canonical, fingerprint, write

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
    import json
    write(destination / 'build.json', build)
    catalogue, loaders = [], []
    for row, candidate in validated:
        name = row['id'].replace(':', '-')
        payload = {'detail': candidate['detail'], 'content': candidate['contents'][0]}
        if provenance and row['id'] in provenance:
            payload['provenance'] = provenance[row['id']]
        write(destination / (name + '.json'), payload)
        # Keep complete precomputed data opaque to the native bytecode compiler too.
        serialized = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(',', ':'))
        (destination / (name + '.js')).write_text('export default JSON.parse(' + json.dumps(serialized) + ');\n')
        loaders.append("  '" + row['id'] + "': () => import('./" + name + ".js'),")
        item = {'id': row['id'], 'infinitive': row['lemma'],
                'source': {'snapshot': report['inventoryHash'], 'lemma': row['lemma']}}
        if meanings and meanings.get(row['id']):
            item['shortMeaning'] = meanings[row['id']]
        catalogue.append(item)
    write(destination / 'catalogue.json', catalogue)
    (destination / 'loaders.js').write_text('export const loaders = {\n' + '\n'.join(loaders) + '\n};\n')
    write(destination / 'checkpoint.json', {k: report[k] for k in ('partialDevelopmentData', 'releaseAuthorized', 'expectedEntries', 'usableEntries', 'unresolvedEntries')})
    (destination / 'loaders.d.ts').write_text("import type { LoadedVerbRecord } from '../contracts.ts';\nexport const loaders: Readonly<Record<string, (() => Promise<{default: LoadedVerbRecord}>) | undefined>>;\n")
    (destination / 'metadata.js').write_text("import build from './build.json' with { type: 'json' };\nimport catalogue from './catalogue.json' with { type: 'json' };\nexport { build, catalogue };\n")
    (destination / 'metadata.d.ts').write_text("import type { BuildDefinition, CatalogueEntry } from '../contracts.ts';\nexport const build: BuildDefinition;\nexport const catalogue: readonly CatalogueEntry[];\n")
    return catalogue
