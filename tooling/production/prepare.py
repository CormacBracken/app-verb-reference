"""Prepare disposable offline assets from saved canonical inputs, without providers."""
import shutil
import hashlib

from tooling.corpus.common import read, write

from tooling.production.runner import ROOT, run, bundle, validated_review_snapshot


def input_stamp():
    """Detect concurrent changes, including original paid-review receipt dependencies."""
    paths = [ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json']
    paths += sorted((ROOT / 'corpus/production').rglob('*'))
    paths += sorted((ROOT / 'tooling').rglob('*.py'))
    digest = hashlib.sha256()
    for path in paths:
        if not path.is_file() or 'output' in path.parts or (path.suffix not in ('.json', '.py') and 'evidence-store' not in path.parts):
            continue
        digest.update(str(path.relative_to(ROOT)).encode())
        with path.open('rb') as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    return digest.hexdigest()


def artifact_hashes(destination):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(destination.iterdir()) if path.name != 'preparation.json'}


def prepare():
    destination = ROOT / 'src/linguistic/production'
    try:
        stamp = input_stamp()
        receipt = read(destination / 'preparation.json')
        if receipt['inputHash'] == stamp and receipt['artifacts'] == artifact_hashes(destination) and input_stamp() == stamp:
            print('Offline assets are current (inputs, reviews and every artifact verified).')
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass
    # Invalidate before regeneration: failure cannot reuse an older bundle.
    if destination.exists():
        shutil.rmtree(destination)
    output = ROOT / 'corpus/work/offline-build'
    stamp = input_stamp()
    reviews = validated_review_snapshot(ROOT / 'corpus/production', ROOT / 'corpus/inventory.json',
                                        ROOT / 'corpus/requirements.json')
    report = run(ROOT / 'corpus/production', output,
                 inventory_path=ROOT / 'corpus/inventory.json',
                 requirements_path=ROOT / 'corpus/requirements.json', review_snapshot=reviews)
    if any(row['status'] == 'technical-error' for row in report['entries']):
        raise RuntimeError('Offline generation failed; refusing to package partial technical output')
    try:
        bundle(output, destination, inputs=ROOT / 'corpus/production',
               inventory_path=ROOT / 'corpus/inventory.json',
               requirements_path=ROOT / 'corpus/requirements.json', review_snapshot=reviews)
        if input_stamp() != stamp:
            raise RuntimeError('Canonical inputs or review evidence changed during preparation; retry')
        write(destination / 'preparation.json', {'inputHash': stamp,
                                                'artifacts': artifact_hashes(destination)})
    except BaseException:
        if destination.exists():
            shutil.rmtree(destination)
        raise
    print(f"Prepared {report['usableEntries']} reviewed entries (partial development corpus).")


if __name__ == '__main__':
    prepare()
