"""Lean packaging from preserved entries, without per-entry review gates."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tooling.corpus.common import fingerprint, read, write
from tooling.production import lean
from tooling.production.prepare import prepare

ROOT = Path(__file__).resolve().parents[2]
PRESERVED_IDS = (
    'es:entry-09157', 'es:entry-09734', 'es:entry-05139', 'es:entry-07412',
    'es:entry-05700', 'es:entry-09828', 'es:entry-09018', 'es:entry-01828',
    'es:entry-01525', 'es:entry-05916', 'es:entry-07800', 'es:entry-01588',
    'es:entry-06457', 'es:entry-06797', 'es:entry-00879', 'es:entry-09922',
    'es:entry-08871', 'es:entry-09391',
)


class LeanPackagingTests(unittest.TestCase):
    def corpus(self, root):
        """Copy only canonical expansion inputs; deliberately omit review evidence."""
        production = root / 'corpus/production'
        production.mkdir(parents=True)
        source = ROOT / 'corpus/production'
        for name in ('rules', 'templates', 'matches', 'sources'):
            shutil.copyfile(source / (name + '.json'), production / (name + '.json'))
        records = [record for record in read(source / 'lexicon.json')['records']
                   if record['entry_id'] in PRESERVED_IDS]
        self.assertEqual(len(PRESERVED_IDS), len(records))
        write(production / 'lexicon.json', {'records': records})
        for name in ('inventory.json', 'requirements.json'):
            shutil.copyfile(ROOT / 'corpus' / name, root / 'corpus' / name)
        (root / 'corpus/lean').mkdir(parents=True)
        shutil.copyfile(ROOT / 'corpus/lean/preserved.json', root / 'corpus/lean/preserved.json')
        return root / 'corpus/lean/preserved.json'

    def test_lean_bundle_uses_preserved_content_in_inventory_order_without_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            destination = base / 'bundle'
            catalogue = lean.bundle_preserved(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            inventory = read(base / 'corpus/inventory.json')
            selected = [entry['id'] for entry in inventory['entries']
                        if entry['id'] in set(PRESERVED_IDS)]
            self.assertEqual(selected, [entry['id'] for entry in catalogue])
            self.assertEqual(['ser', 'tener', 'estar', 'poder', 'hacer'],
                             [entry['infinitive'] for entry in catalogue[:5]])
            manifest = read(manifest_path)
            pinned = {entry['id']: entry for entry in manifest['entries']}
            for item in catalogue:
                payload = read(destination / (item['id'].replace(':', '-') + '.json'))
                self.assertEqual(pinned[item['id']]['candidateHash'], fingerprint({
                    'detail': payload['detail'], 'contents': [payload['content']]}))
                self.assertEqual('en', payload['content']['userLanguage'])
                self.assertEqual(item['id'], payload['detail']['entryId'])
                self.assertTrue(payload['provenance']['preserved'])
                self.assertIn(payload['provenance']['origin'], ('source', 'generated'))
            self.assertFalse((destination / 'manifest.json').read_text().find('reviewSnapshotHash') >= 0)
            package_manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-preserved', package_manifest['packaging'])
            self.assertEqual(len(PRESERVED_IDS), package_manifest['preservedEntries'])
            self.assertFalse(list(destination.rglob('*.review.json')))

    def test_lean_bundle_rejects_changed_preserved_forms_or_glosses(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            lexicon_path = base / 'corpus/production/lexicon.json'
            lexicon = read(lexicon_path)
            record = next(record for record in lexicon['records']
                          if record['entry_id'] == 'es:entry-00879')
            record['english']['base'] = 'feel sorry'
            write(lexicon_path, lexicon)
            with self.assertRaisesRegex(ValueError, 'Preserved content changed'):
                lean.bundle_preserved(
                    base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                    inventory_path=base / 'corpus/inventory.json',
                    requirements_path=base / 'corpus/requirements.json')
            self.assertFalse((base / 'bundle').exists())

    def test_lean_bundle_rejects_manifest_order_that_changes_frequency_order(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            manifest = read(manifest_path)
            manifest['entries'].reverse()
            write(manifest_path, manifest)
            with self.assertRaisesRegex(ValueError, 'inventory frequency order'):
                lean.bundle_preserved(
                    base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                    inventory_path=base / 'corpus/inventory.json',
                    requirements_path=base / 'corpus/requirements.json')

    def test_prepare_uses_lean_manifest_and_does_not_require_review_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            destination = base / 'src/linguistic/production'
            with patch('tooling.production.prepare.ROOT', base):
                prepare()
                first = {path.name: path.read_bytes() for path in destination.iterdir()}
                prepare()
                self.assertEqual(first, {path.name: path.read_bytes() for path in destination.iterdir()})
                (destination / 'catalogue.json').write_text('broken')
                prepare()
                self.assertEqual(first, {path.name: path.read_bytes() for path in destination.iterdir()})
                receipt = read(destination / 'preparation.json')
                self.assertEqual('lean-preserved', receipt['mode'])
                self.assertFalse((base / 'corpus/production/review-evidence').exists())
            manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-preserved', manifest['packaging'])
            self.assertEqual(len(PRESERVED_IDS), manifest['preservedEntries'])

    def test_prepare_ignores_unrelated_concurrent_production_files(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            destination = base / 'src/linguistic/production'
            live = base / 'corpus/production/highest-frequency'
            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_preserved',
                        wraps=lean.bundle_preserved) as bundle):
                prepare()
                first = {path.name: path.read_bytes() for path in destination.iterdir()}
                self.assertEqual(1, bundle.call_count)

                live.mkdir(parents=True)
                (live / 'job.log').write_text('concurrent work\n')
                (live / 'job-status.json').write_text('{"status": "running"}\n')
                (live / 'continuation-status.json').write_text('{"status": "running"}\n')
                evidence = base / 'corpus/production/evidence-store/objects/aa'
                evidence.mkdir(parents=True)
                (evidence / 'blob').write_bytes(b'concurrent evidence')
                (base / 'corpus/lean/unrelated.json').write_text('{"note": "unrelated"}\n')

                prepare()
                self.assertEqual(1, bundle.call_count)
                self.assertEqual(first, {path.name: path.read_bytes()
                                         for path in destination.iterdir()})

                manifest_path = base / 'corpus/lean/preserved.json'
                manifest_path.write_text(manifest_path.read_text() + '\n')
                prepare()
                self.assertEqual(2, bundle.call_count)


if __name__ == '__main__':
    unittest.main()
