"""Isolated synthetic 10,291-entry compiler fixture; never a production approval."""
import argparse
import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from tooling.corpus.common import read
from tooling.production.compact import payload_from_compact
from tooling.production.runner import ROOT, _write_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample-directory', type=Path, default=ROOT / 'src/linguistic/production')
    production = parser.parse_args().sample_directory
    build = read(production / 'build.json')
    sample_chunk = next((production / 'chunks').glob('corpus-*.vdata'))
    chunk = read(sample_chunk)['entries']
    sample_identity, sample_compact = next(iter(chunk.items()))
    sample = payload_from_compact(sample_identity, sample_compact,
                                  build['requiredUses'])
    with tempfile.TemporaryDirectory(prefix='synthetic-scale-', dir=ROOT / 'corpus/work') as temporary:
        root = Path(temporary)
        shutil.copytree(ROOT / 'src', root / 'src', ignore=shutil.ignore_patterns('production'))
        for name in ('tsconfig.json', 'package.json', 'App.tsx', 'index.ts'):
            shutil.copyfile(ROOT / name, root / name)
        (root / 'node_modules').symlink_to(ROOT / 'node_modules', target_is_directory=True)
        destination = root / 'src/linguistic/production'
        destination.mkdir()

        def entries():
            for number in range(10291):
                identity = f'synthetic:entry-{number:05}'
                record = copy.deepcopy(sample)
                record['detail']['entryId'] = record['content']['entryId'] = identity
                meanings = record['content']['cells']
                for cell in record['detail']['cells']:
                    old_id = cell['id']
                    cell['id'] = identity + '-cell-' + cell['useId'].split('-')[-1]
                    meanings[cell['id']] = meanings.pop(old_id)
                yield ({'id': identity, 'lemma': f'synthetic-{number}'},
                       {'detail': record['detail'], 'contents': [record['content']]})

        report = dict(partialDevelopmentData=True, releaseAuthorized=False,
                      expectedEntries=10291, usableEntries=0, unresolvedEntries=10291,
                      inventoryHash='explicitly-synthetic-no-approval')
        synthetic_build = {**build, 'fixture': True,
                           'contentVersion': 'synthetic-scale-no-production-approval'}
        _write_bundle(destination, synthetic_build, entries(), report)
        subprocess.run([str(ROOT / 'node_modules/.bin/tsc'), '--noEmit'], cwd=root, check=True,
                       env={k: v for k, v in os.environ.items() if k != 'NODE_OPTIONS'})
        print('Default-heap strict typecheck passed with 10,291 isolated synthetic entries.')


if __name__ == '__main__':
    main()
