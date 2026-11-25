"""Saved compact decisions to offline app data; no provider calls or benchmark gates."""
from pathlib import Path
import inspect
import hashlib
from dataclasses import dataclass
import os
import tempfile
import shutil

from tooling.benchmark.expand import expand_entry
from tooling.benchmark.runner import input_units as benchmark_input_units, mechanical
from tooling.corpus.common import canonical, fingerprint, read, require, write
from tooling.corpus.inventory import build_definition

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


def save_state(path, row):
    """Keep exhausted state-write failures visible without stopping the batch."""
    try:
        atomic_write(path, row)
    except OSError as error:
        row.update(status='technical-error', usable=False, unresolved=[str(error)],
                   technicalFailure={'entryId': row['id'], 'scope': str(error)})


def cached_entry(state_path, candidate_path, entry, units, uses):
    """A state commits its candidate hash; interrupted pairs are rebuilt locally."""
    try:
        if not state_path.exists() or not candidate_path.exists():
            return None
        state = boundary('read', state_path, lambda: read(state_path))
        candidate = boundary('read', candidate_path, lambda: read(candidate_path))
        if (state['status'] in ('usable', 'review-required', 'incomplete') and
                isinstance(state['unresolved'], list) and
                all(isinstance(reason, str) for reason in state['unresolved']) and
                state['inputs'] == units and state['id'] == entry['id'] and
                state['candidateHash'] == fingerprint(candidate) and
                not mechanical(entry, candidate, uses)):
            return {'candidate': candidate, 'unresolved': state['unresolved']}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        pass
    return None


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


def validate_review_decision(decision):
    unit = decision.get('unit') if isinstance(decision, dict) else None
    require(isinstance(unit, str) and unit, 'Missing review scope')
    require(decision['verdict'] in ('pass', 'dispute') and
            isinstance(decision['reason'], str) and decision['reason'].strip() and
            isinstance(decision['evidence'], list) and decision['evidence'] and
            all(isinstance(item, str) and item.strip() for item in decision['evidence']),
            'Incomplete review')
    require(isinstance(decision['inputHash'], str) and len(decision['inputHash']) == 64 and
            all(char in '0123456789abcdef' for char in decision['inputHash']), 'Missing input binding')


def validate_review_header(review, inputs):
    """Validate one artifact before saving it or starting a corpus rebuild."""
    reviewer = review['reviewer']
    if reviewer['kind'] == 'external-api':
        from tooling.production.compact_review import review_artifact
        from tooling.production.enrichment import COHORTS
        cohort = review.get('cohort','highest-frequency')
        require(cohort in COHORTS, 'Unknown paid review cohort')
        require(review == review_artifact(review['paidReview'], inputs/cohort), 'Unbound paid review')
    require(reviewer['kind'] in ('account-subagent', 'external-api') and
            all(isinstance(reviewer[field], str) and reviewer[field].strip()
                for field in ('model', 'effort')), 'Unidentified reviewer')
    require(isinstance(review['decisions'], list), 'Missing decisions')


def preflight_review(review, inputs):
    validate_review_header(review, inputs)
    for decision in review['decisions']:
        validate_review_decision(decision)
    return review


def review_records(inputs):
    """Validate saved judgments once for a consistent build snapshot."""
    decisions, invalid = [], []
    for path in sorted((inputs / 'review-evidence').glob('*.json')):
        try:
            review = boundary('read', path, lambda: read(path))
            validate_review_header(review, inputs)
            reviewer = review['reviewer']
            for decision in review['decisions']:
                unit = decision.get('unit') if isinstance(decision, dict) else None
                try:
                    validate_review_decision(decision)
                    decisions.append({**decision, 'artifact': path.name, 'reviewer': reviewer})
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    scope = unit if isinstance(unit, str) and unit else None
                    invalid.append({'artifact': path.name, 'unit': scope, 'reason': str(error)})
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
            invalid.append({'artifact': path.name, 'unit': None, 'reason': str(error)})
    return decisions, invalid


@dataclass(frozen=True)
class ReviewSnapshot:
    inputs: Path
    inventory_path: Path
    requirements_path: Path
    dependency_hash: str
    records_hash: str
    records: tuple


def review_dependencies(inputs, inventory_path, requirements_path):
    """Bind the snapshot to saved receipts and all material they can reference."""
    inputs = Path(inputs).resolve()
    paths = [Path(inventory_path).resolve(), Path(requirements_path).resolve()]
    paths += sorted(path for path in inputs.rglob('*') if path.is_file()
                    and 'output' not in path.relative_to(inputs).parts
                    and (path.suffix == '.json' or 'evidence-store' in path.relative_to(inputs).parts))
    paths += sorted((ROOT / 'tooling').rglob('*.py'))
    if not (inputs / 'matches.json').exists():
        paths.append(ROOT / 'corpus/production/matches.json')
    digest = hashlib.sha256()
    for path in paths:
        name = str(path.resolve()).encode()
        digest.update(len(name).to_bytes(8, 'big'))
        digest.update(name)
        with path.open('rb') as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    return digest.hexdigest()


def validated_review_snapshot(inputs, inventory_path=None, requirements_path=None):
    inputs = Path(inputs).resolve()
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json').resolve()
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json').resolve()
    before = review_dependencies(inputs, inventory_path, requirements_path)
    records = review_records(inputs)
    require(review_dependencies(inputs, inventory_path, requirements_path) == before,
            'Review dependencies changed during validation; retry')
    return ReviewSnapshot(inputs, inventory_path, requirements_path, before, fingerprint(records), records)


def check_review_snapshot(snapshot, inputs, inventory_path, requirements_path):
    require(isinstance(snapshot, ReviewSnapshot) and snapshot.inputs == Path(inputs).resolve()
            and snapshot.inventory_path == Path(inventory_path).resolve()
            and snapshot.requirements_path == Path(requirements_path).resolve()
            and snapshot.records_hash == fingerprint(snapshot.records), 'Invalid review snapshot')
    require(snapshot.dependency_hash == review_dependencies(inputs, inventory_path, requirements_path),
            'Review dependencies changed; retry with a fresh snapshot')
    return snapshot.records


def reviews_for(inputs, units, snapshot=None, inventory=None, resolutions=None):
    """Keep original judgments; changed dependencies require fresh review."""
    decisions, invalid = snapshot if snapshot is not None else review_records(inputs)
    invalid = [item for item in invalid if item['unit'] is None or item['unit'] in units]
    from tooling.production.resolutions import apply, decision_hash
    try:
        holds, resolved, resolution_bindings = apply(inputs,units,decisions,inventory,resolutions)
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as error:
        holds, resolved, resolution_bindings = [{'reason':str(error)}], set(), {}
    missing, stale, disputes, resolved_disputes = [], [], [], []
    for unit, digest in units.items():
        related = [d for d in decisions if d['unit'] == unit]
        current = [d for d in related if d['inputHash'] == digest]
        stale.extend(d for d in related if d['inputHash'] != digest)
        if not current:
            missing.append(unit)
        for decision in related:
            if decision['verdict'] != 'pass' and decision_hash(decision) in resolved:
                resolved_disputes.append(decision)
            elif decision['verdict'] != 'pass' and (decision in current or unit in resolution_bindings):
                disputes.append(decision)
    return {'passed': not (missing or disputes or invalid or holds), 'missing': missing,
            'stale': stale, 'disputes': disputes, 'invalid': invalid,
            'resolutionHolds':holds,'resolvedDisputes':resolved_disputes}


def lexical_inputs(records, registry):
    """Quarantine invalid identities without discarding unrelated lexical work."""
    require(isinstance(records, list), 'Expected lexical record array')
    lexicon, exceptions, duplicates = {}, [], set()
    for index, record in enumerate(records):
        identity = record.get('entry_id') if isinstance(record, dict) else None
        if not isinstance(identity, str) or identity not in registry:
            exceptions.append({'recordIndex': index, 'entryId': identity,
                               'reason': 'Missing or unknown lexical identity'})
        elif identity in lexicon:
            duplicates.add(identity)
            exceptions.append({'recordIndex': index, 'entryId': identity,
                               'reason': 'Duplicate lexical identity'})
        else:
            lexicon[identity] = record
    for identity in duplicates:
        del lexicon[identity]
    return lexicon, exceptions, duplicates


def source_inputs_hash(inputs, inventory=None, resolutions=None):
    paths = [inputs / (name + '.json') for name in ('lexicon', 'rules', 'templates')]
    matches = inputs / 'matches.json'
    paths.append(matches if matches.exists() else ROOT / 'corpus/production/matches.json')
    from tooling.production.resolutions import definitions
    material = list(definitions(inputs,inventory)) if resolutions is None else [(r,h) for r,h,_ in resolutions]
    return fingerprint([*[read(path) for path in paths],material])


def run(inputs, output, inventory_path=None, requirements_path=None, *, review_snapshot=None):
    """Persist each entry before moving on, with all intended identities in the report."""
    inputs, output = Path(inputs), Path(output)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    snapshot = review_snapshot or validated_review_snapshot(inputs, inventory_path, requirements_path)
    review_snapshot = check_review_snapshot(snapshot, inputs, inventory_path, requirements_path)
    inventory = read(inventory_path)
    from tooling.production.resolutions import resolution_snapshot
    resolutions = resolution_snapshot(inputs,inventory)
    source_stamp = source_inputs_hash(inputs,inventory,resolutions)
    requirements = read(requirements_path or ROOT / 'corpus/requirements.json')
    entries, uses = inventory['entries'], requirements['build']['requiredUses']
    require(len(entries) == 10291 and len({e['id'] for e in entries}) == 10291, 'Expected complete pinned inventory')
    require(len(uses) == 279 and len({u['useId'] for u in uses}) == 279, 'Expected 279 independent required uses')
    require(entries == sorted(entries, key=lambda e: (-e['count'], e['lemma'])), 'Inventory frequency order changed')
    records = read(inputs / 'lexicon.json')['records']
    registry = {e['id']: e for e in entries}
    lexicon, exceptions, duplicates = lexical_inputs(records, registry)
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    matches_path = inputs / 'matches.json'
    if not matches_path.exists():
        matches_path = ROOT / 'corpus/production/matches.json'
    matches = {entry['id']: entry for entry in read(matches_path)['entries']}
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for entry in entries:
        identity = entry['id']
        row = {**entry, 'requiredCells': len(uses), 'renderedCells': 0,
               'morphologyComplete': False, 'englishComplete': False, 'usable': False,
               'status': 'lexical-input-missing'}
        if matches:
            exact = matches.get(identity, {}).get('status') == 'exact-match'
            row.update(sourceAssignment='exact-match' if exact else 'unresolved',
                       sourceAssignmentComplete=exact)
        if identity in duplicates:
            row.update(status='input-error', unresolved=['Duplicate lexical identity'])
            save_state(output / 'states' / (identity.replace(':', '-') + '.json'), row)
            rows.append(row)
            continue
        if identity not in lexicon:
            rows.append(row)
            continue
        record = lexicon[identity]
        state_path = output / 'states' / (identity.replace(':', '-') + '.json')
        candidate_path = output / 'entries' / (identity.replace(':', '-') + '.json')
        try:
            require(record['lemma'] == entry['lemma'], 'Lexical lemma differs from source identity')
            if matches and not row['sourceAssignmentComplete']:
                provenance = record.get('provenance', {})
                if (isinstance(provenance, dict) and
                        provenance.get('kind') in ('inferred', 'source_attested') and
                        provenance.get('assignment') and provenance.get('evidence')):
                    row.update(sourceAssignment=provenance['kind'].replace('_', '-'),
                               sourceAssignmentComplete=True)
                else:
                    row.update(status='source-assignment-missing',
                               unresolved=['Source gap requires an explicit attested or inferred assignment and evidence'])
                    save_state(state_path, row)
                    rows.append(row)
                    continue
            units = input_units(record, rules, templates, requirements)
            result = cached_entry(state_path, candidate_path, entry, units, uses)
            reused = result is not None
            if not reused:
                result = expand_production_entry(record, requirements, rules, templates)
            candidate = result['candidate']
            errors = mechanical(entry, candidate, uses)
            review = reviews_for(inputs, units, review_snapshot, inventory, resolutions)
            lexical_unresolved = list(record.get('unresolved', []))
            realized_uses = {cell['useId']:cell['realization']['kind'] for cell in candidate['detail']['cells']}
            for scope in templates.get('required_lexical_gloss_overrides', []):
                for use in uses:
                    if (use['categoryId'] == 'es:' + scope['category'] and
                            use.get('subjectId') == 'es:' + scope['subject'] and
                            realized_uses.get(use['useId']) != 'absence' and
                            not record.get('gloss_overrides', {}).get(use['useId'])):
                        lexical_unresolved.append(use['useId'] + ': required scoped English gloss missing')
            complete = not (errors or result['unresolved'] or lexical_unresolved)
            usable = complete and review['passed']
            row.update(renderedCells=len(candidate['detail']['cells']),
                       morphologyComplete=len(candidate['detail']['cells']) == len(uses),
                       englishComplete=not errors and len(candidate['contents'][0]['cells']) == len(uses),
                       usable=usable, status='usable' if usable else 'review-required' if complete else 'incomplete',
                       inputs=units, candidateHash=fingerprint(candidate), mechanicalErrors=errors,
                       unresolved=result['unresolved'], lexicalUnresolved=lexical_unresolved,
                       review=review)
            if not reused:
                atomic_write(candidate_path, candidate)
            save_state(state_path, row)
        except OSError as error:
            row.update(status='technical-error', usable=False, unresolved=[str(error)],
                       technicalFailure={'entryId': identity, 'scope': str(error)})
            save_state(state_path, row)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
            row.update(status='input-error', unresolved=[str(error)])
            save_state(output / 'states' / (identity.replace(':', '-') + '.json'), row)
        rows.append(row)
    report = {'schemaVersion': 1, 'partialDevelopmentData': True, 'releaseAuthorized': False,
              'inventoryHash': fingerprint(inventory), 'requirementsHash': fingerprint(requirements),
              'sourceInputsHash': source_stamp,
              'reviewSnapshotHash': fingerprint(review_snapshot),
              'expectedEntries': len(entries), 'expectedCells': len(entries) * len(uses),
              'morphologyCompleteEntries': sum(r['morphologyComplete'] for r in rows),
              'englishCompleteEntries': sum(r['englishComplete'] for r in rows),
              'reviewReadyEntries': sum(r.get('review', {}).get('passed', False) for r in rows),
              'usableEntries': sum(r['usable'] for r in rows),
              'missingLexicalInputs': sum(r['status'] == 'lexical-input-missing' for r in rows),
              'unresolvedEntries': sum(not r['usable'] for r in rows),
              'sourceAssignedEntries': sum(r.get('sourceAssignmentComplete', False) for r in rows),
              'unresolvedSourceAssignments': sum(r.get('sourceAssignment') == 'unresolved' for r in rows),
              'inputExceptions': exceptions, 'entries': rows}
    require(source_inputs_hash(inputs,read(inventory_path or ROOT / 'corpus/inventory.json')) == source_stamp,
            'Compact inputs changed during generation; rebuild required')
    check_review_snapshot(snapshot, inputs, inventory_path, requirements_path)
    atomic_write(output / 'report.json', report)
    return report


def invalidate_bundle(output, destination, requirements_path=None, inputs=None, inventory_path=None):
    """Guard canonical sources, then make an older artifact set unavailable."""
    output, destination = Path(output), Path(destination)
    inputs = Path(inputs or ROOT / 'corpus/production')
    target = destination.resolve()
    protected_directories = (inputs.resolve(), output.resolve())
    protected_files = (ROOT / 'corpus/inventory.json',
                       Path(inventory_path or ROOT / 'corpus/inventory.json'),
                       Path(requirements_path or ROOT / 'corpus/requirements.json'),
                       ROOT / 'src/linguistic/contracts.ts')
    require(not any(target == path or target in path.parents or path in target.parents
                    for path in protected_directories) and
            not any(target == path.resolve() or target in path.resolve().parents
                    for path in protected_files),
            'Bundle destination overlaps canonical inputs or runner output')
    if destination.exists():
        shutil.rmtree(destination)


def bundle(output, destination, requirements_path=None, inputs=None, *, review_snapshot=None, inventory_path=None):
    """Package only complete reviewed entries. Runtime imports no validation/tooling."""
    output, destination = Path(output), Path(destination)
    inputs = Path(inputs or ROOT / 'corpus/production')
    invalidate_bundle(output, destination, requirements_path, inputs, inventory_path)
    inventory_path = Path(inventory_path or ROOT / 'corpus/inventory.json')
    requirements_path = Path(requirements_path or ROOT / 'corpus/requirements.json')
    snapshot = review_snapshot or validated_review_snapshot(inputs, inventory_path, requirements_path)
    review_snapshot = check_review_snapshot(snapshot, inputs, inventory_path, requirements_path)
    report = read(output / 'report.json')
    requirements = read(requirements_path or ROOT / 'corpus/requirements.json')
    require(report['requirementsHash'] == fingerprint(requirements), 'Rebuild required: requirements changed')
    require(fingerprint(requirements['build']) == fingerprint(build_definition()),
            'Invalid pinned Spanish build metadata')
    inventory = read(inventory_path)
    require(report['inventoryHash'] == fingerprint(inventory), 'Rebuild required: inventory changed')
    from tooling.production.resolutions import resolution_snapshot
    resolutions = resolution_snapshot(inputs,inventory)
    require(report.get('sourceInputsHash') == source_inputs_hash(inputs,inventory,resolutions),
            'Rebuild required: compact inputs changed')
    records, _, duplicates = lexical_inputs(read(inputs / 'lexicon.json')['records'],
                                   {e['id']: e for e in inventory['entries']})
    rules, templates = read(inputs / 'rules.json'), read(inputs / 'templates.json')
    require(not duplicates, 'Duplicate lexical identities')
    rows = [r for r in report['entries'] if r['usable']]
    registry = {e['id']: e for e in inventory['entries']}
    included_ids = {row['id'] for row in rows}
    require([r['id'] for r in rows] == [e['id'] for e in inventory['entries'] if e['id'] in included_ids],
            'Inventory order changed')
    require(bool(rows), 'No complete reviewed entries to bundle')
    build = {**requirements['build'], 'contentVersion': 'production-partial-' + fingerprint([r['candidateHash'] for r in rows])[:12]}
    from tooling.corpus.validation import validate_candidate
    validated = []
    require(report.get('reviewSnapshotHash') == fingerprint(review_snapshot),
            'Rebuild required: independent review changed')
    for row in rows:
        require(row['lemma'] == registry[row['id']]['lemma'], 'Inventory identity changed')
        require(row['id'] in records, 'Rebuild required: lexical input removed')
        units = input_units(records[row['id']], rules, templates, requirements)
        require(units == row['inputs'], 'Rebuild required: compact inputs changed')
        require(reviews_for(inputs, units, review_snapshot, inventory, resolutions)['passed'], 'Rebuild required: independent review changed')
        candidate = read(output / 'entries' / (row['id'].replace(':', '-') + '.json'))
        require(fingerprint(candidate) == row['candidateHash'], 'Changed candidate; rebuild required')
        require(not mechanical(row, candidate, build['requiredUses']) and
                not validate_candidate(row, candidate, build['requiredUses']), 'Invalid candidate')
        validated.append((row, candidate))
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.corpus-', dir=destination.parent))
    try:
        catalogue = _write_bundle(staging, build, validated, report)
        write(staging / 'manifest.json', {
            'inventoryHash': report['inventoryHash'],
            'requirementsHash': report['requirementsHash'],
            'entryInputsHash': fingerprint([row['inputs'] for row, _ in validated]),
            'reviewSnapshotHash': fingerprint(review_snapshot),
        })
        require(report.get('sourceInputsHash') == source_inputs_hash(inputs,read(inventory_path)),
                'Rebuild required: compact inputs changed during packaging')
        check_review_snapshot(snapshot, inputs, inventory_path, requirements_path)
        os.replace(staging, destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return catalogue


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
