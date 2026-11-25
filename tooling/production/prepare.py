"""Prepare disposable offline assets from saved canonical inputs, without providers."""
import shutil
import hashlib
from pathlib import Path

from tooling.corpus.common import read, write

from tooling.production import lean
from tooling.production.runner import ROOT


CODE_ROOT = Path(__file__).resolve().parents[2]

DATA_INPUTS = (
    'corpus/inventory.json',
    'corpus/requirements.json',
    'corpus/lean/preserved.json',
    'corpus/lean/representative.json',
    'corpus/production/lexicon.json',
    'corpus/production/rules.json',
    'corpus/production/templates.json',
)

CODE_INPUTS = (
    'tooling/production/prepare.py',
    'tooling/production/lean.py',
    'tooling/production/partial.py',
    'tooling/production/runner.py',
    'tooling/benchmark/expand.py',
    'tooling/benchmark/runner.py',
    'tooling/corpus/common.py',
    'tooling/corpus/inventory.py',
    'tooling/corpus/validation.py',
)


def input_stamp():
    """Detect changes to the lean packager's exact data inputs and code."""
    paths = [(name, ROOT / name) for name in DATA_INPUTS]
    paths += [(name, CODE_ROOT / name) for name in CODE_INPUTS]
    digest = hashlib.sha256()
    for name, path in paths:
        if not path.is_file():
            continue
        digest.update(name.encode())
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
        if (receipt.get('mode') == 'lean-representative' and receipt['inputHash'] == stamp and
                receipt['artifacts'] == artifact_hashes(destination) and input_stamp() == stamp):
            print('Offline assets are current (lean manifests and every artifact verified).')
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass
    # Invalidate before regeneration: failure cannot reuse an older bundle.
    if destination.exists():
        shutil.rmtree(destination)
    stamp = input_stamp()
    try:
        catalogue = lean.bundle_lean(
            ROOT / 'corpus/production', destination,
            manifest_path=ROOT / 'corpus/lean/preserved.json',
            representative_path=ROOT / 'corpus/lean/representative.json',
            inventory_path=ROOT / 'corpus/inventory.json',
            requirements_path=ROOT / 'corpus/requirements.json')
        if input_stamp() != stamp:
            raise RuntimeError('Canonical inputs or lean manifests changed during preparation; retry')
        write(destination / 'preparation.json', {'inputHash': stamp,
                                                'artifacts': artifact_hashes(destination),
                                                'mode': 'lean-representative'})
    except BaseException:
        if destination.exists():
            shutil.rmtree(destination)
        raise
    print(f"Prepared {len(catalogue)} lean entries (partial development corpus).")


if __name__ == '__main__':
    prepare()
