"""Prepare disposable offline assets from saved canonical inputs, without providers."""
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
    'corpus/lean/full.json',
    'corpus/lean/gloss-corrections.json',
    'docs/evidence/corpus/gloss-audit-hcf3-aligned.csv',
    'corpus/lean/form-only.json',
    'corpus/lean/gap-forms.json',
    'corpus/production/matches.json',
    'corpus/production/lexicon.json',
    'corpus/production/rules.json',
    'corpus/production/templates.json',
)

CODE_INPUTS = (
    'tooling/production/prepare.py',
    'tooling/production/compact.py',
    'tooling/production/lean.py',
    'tooling/production/lean_forms.py',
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
    return {path.relative_to(destination).as_posix():
            hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(destination.rglob('*'))
            if path.is_file() and path.name != 'preparation.json'}


def prepare():
    destination = ROOT / 'src/linguistic/production'
    full_path = ROOT / 'corpus/lean/full.json'
    form_only_path = ROOT / 'corpus/lean/form-only.json'
    gap_forms_path = ROOT / 'corpus/lean/gap-forms.json'
    full = full_path.is_file() and form_only_path.is_file()
    referenced_gap_forms_path = None
    if full and 'gapFormsHash' in read(full_path):
        if not gap_forms_path.is_file():
            raise RuntimeError(
                f'Full lean packaging references missing gap forms: {gap_forms_path}. '
                'Restore the pinned gap-form manifest before preparing offline assets.')
        referenced_gap_forms_path = gap_forms_path
    mode = lean.FORM_ONLY_PACKAGING if full else 'lean-representative'
    try:
        stamp = input_stamp()
        receipt = read(destination / 'preparation.json')
        if (receipt.get('mode') == mode and receipt['inputHash'] == stamp and
                receipt['artifacts'] == artifact_hashes(destination) and input_stamp() == stamp):
            print('Offline assets are current (lean manifests and every artifact verified).')
            return
    except (OSError, ValueError, KeyError, TypeError):
        pass
    stamp = input_stamp()
    catalogue = lean.bundle_lean(
        ROOT / 'corpus/production', destination,
        manifest_path=ROOT / 'corpus/lean/preserved.json',
        representative_path=ROOT / 'corpus/lean/representative.json',
        inventory_path=ROOT / 'corpus/inventory.json',
        requirements_path=ROOT / 'corpus/requirements.json',
        full_path=full_path if full else None,
        form_only_path=form_only_path if full else None,
        gap_forms_path=referenced_gap_forms_path)
    if input_stamp() != stamp:
        raise RuntimeError('Canonical inputs or lean manifests changed during preparation; retry')
    write(destination / 'preparation.json', {'inputHash': stamp,
                                            'artifacts': artifact_hashes(destination),
                                            'mode': mode})
    label = 'full development corpus' if full else 'partial development corpus'
    print(f'Prepared {len(catalogue)} lean entries ({label}).')


if __name__ == '__main__':
    prepare()
