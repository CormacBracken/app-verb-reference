"""Lean packaging from preserved and representative entries, without review gates."""
from copy import deepcopy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tooling.corpus.common import fingerprint, read, write
from tooling.production import lean
import tooling.production.prepare as prepare_module
from tooling.production.prepare import prepare
from tooling.production.partial import MISSING_GLOSS
from tooling.production.runner import expand_production_entry

ROOT = Path(__file__).resolve().parents[2]
PRESERVED_IDS = (
    'es:entry-09157', 'es:entry-09734', 'es:entry-05139', 'es:entry-07412',
    'es:entry-05700', 'es:entry-09828', 'es:entry-09018', 'es:entry-01828',
    'es:entry-01525', 'es:entry-05916', 'es:entry-07800', 'es:entry-01588',
    'es:entry-06457', 'es:entry-06797', 'es:entry-00879', 'es:entry-09922',
    'es:entry-08871', 'es:entry-09391',
)
REPRESENTATIVE_IDS = (
    'es:entry-06269', 'es:entry-05698', 'es:entry-10225', 'es:entry-02253',
    'es:entry-02745',
)


class LeanPackagingTests(unittest.TestCase):
    def corpus(self, root):
        """Copy only canonical expansion inputs; deliberately omit review evidence."""
        production = root / 'corpus/production'
        production.mkdir(parents=True)
        source = ROOT / 'corpus/production'
        for name in ('rules', 'templates', 'matches', 'sources'):
            shutil.copyfile(source / (name + '.json'), production / (name + '.json'))
        selected_ids = set(PRESERVED_IDS) | set(REPRESENTATIVE_IDS)
        records = [record for record in read(source / 'lexicon.json')['records']
                   if record['entry_id'] in selected_ids]
        self.assertEqual(len(selected_ids), len(records))
        write(production / 'lexicon.json', {'records': records})
        for name in ('inventory.json', 'requirements.json'):
            shutil.copyfile(ROOT / 'corpus' / name, root / 'corpus' / name)
        (root / 'corpus/lean').mkdir(parents=True)
        shutil.copyfile(ROOT / 'corpus/lean/preserved.json', root / 'corpus/lean/preserved.json')
        shutil.copyfile(ROOT / 'corpus/lean/representative.json', root / 'corpus/lean/representative.json')
        return root / 'corpus/lean/preserved.json'

    def test_lean_bundle_uses_preserved_content_in_inventory_order_without_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            inventory = read(base / 'corpus/inventory.json')
            selected = [entry['id'] for entry in inventory['entries']
                        if entry['id'] in set(PRESERVED_IDS) | set(REPRESENTATIVE_IDS)]
            self.assertEqual(selected, [entry['id'] for entry in catalogue])
            self.assertEqual(['ser', 'tener', 'estar', 'poder', 'hacer'],
                             [entry['infinitive'] for entry in catalogue[:5]])
            manifest = read(manifest_path)
            representative = read(base / 'corpus/lean/representative.json')
            expected = {entry['id']: entry for entry in manifest['entries']}
            expected.update({entry['id']: entry for entry in representative['entries']
                             if entry['id'] not in expected})
            for item in catalogue:
                payload = read(destination / (item['id'].replace(':', '-') + '.json'))
                self.assertEqual(expected[item['id']]['candidateHash'], fingerprint({
                    'detail': payload['detail'], 'contents': [payload['content']]}))
                self.assertEqual('en', payload['content']['userLanguage'])
                self.assertEqual(item['id'], payload['detail']['entryId'])
                self.assertEqual(expected[item['id']]['provenance'], payload['provenance'])
                self.assertIn(payload['provenance']['origin'], ('source', 'generated'))
            self.assertFalse((destination / 'manifest.json').read_text().find('reviewSnapshotHash') >= 0)
            package_manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-representative', package_manifest['packaging'])
            self.assertEqual(len(PRESERVED_IDS), package_manifest['preservedEntries'])
            self.assertEqual(len(REPRESENTATIVE_IDS), package_manifest['generatedEntries'])
            self.assertFalse(list(destination.rglob('*.review.json')))

    def test_generated_representatives_use_source_forms_and_person_tense_glosses(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            destination = base / 'bundle'
            lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            examples = {
                'es:entry-06269': ('voy', 'vas', 'andá', 'I go somewhere'),
                'es:entry-05698': ('hablo', 'hablás', 'hablá', 'I speak'),
                'es:entry-10225': ('vivo', 'vivís', 'viví', 'I live'),
                'es:entry-02253': ('como', 'comés', 'comé', 'I eat'),
                'es:entry-02745': ('me debato', 'te debatís', 'debatite',
                                   'I struggle in making a decision'),
            }
            for identity, (first, voseo, command, gloss) in examples.items():
                payload = read(destination / (identity.replace(':', '-') + '.json'))
                cells = {cell['useId']: cell for cell in payload['detail']['cells']}
                meanings = payload['content']['cells']

                def find(category, subject=None, profile=None):
                    return next(cell for cell in cells.values()
                                if cell['categoryId'] == 'es:' + category and
                                cell.get('subjectId') == (None if subject is None else 'es:' + subject) and
                                cell.get('profileId') == (None if profile is None else 'es:' + profile))

                present = find('present', 'yo', 'european')
                self.assertEqual([first], present['realization']['alternatives'])
                self.assertEqual([gloss], meanings[present['id']]['glosses'])
                regional = find('present', 'vos', 'latin-american')
                self.assertEqual([voseo], regional['realization']['alternatives'])
                self.assertIn('Rioplatense voseo', meanings[regional['id']]['glosses'][0])
                imperative = find('affirmative-command', 'vos', 'latin-american')
                self.assertEqual([command], imperative['realization']['alternatives'])
                future = find('future', 'yo', 'european')
                self.assertIn(' will ', meanings[future['id']]['glosses'][0])
                self.assertFalse(payload['provenance']['preserved'])
                self.assertEqual('source', payload['provenance']['origin'])
                self.assertEqual('conjugate-esp', payload['provenance']['sourceId'])
                if identity == 'es:entry-02745':
                    gerund = find('gerund')
                    self.assertEqual(['debatiéndose'], gerund['realization']['alternatives'])
                    absence = next(cell for cell in cells.values()
                                   if cell['categoryId'] == 'es:present' and
                                   not cell.get('subjectId') and
                                   meanings[cell['id']].get('absenceExplanation'))
                    self.assertEqual({'kind': 'absence'}, absence['realization'])
                    self.assertTrue(meanings[absence['id']]['absenceExplanation'])
            representative = read(base / 'corpus/lean/representative.json')
            debatirse = next(entry for entry in representative['entries']
                             if entry['id'] == 'es:entry-02745')
            self.assertEqual(['pronominal', 'regular', 'regional', 'absence'], debatirse['cases'])

    def test_representative_generation_keeps_forms_when_gloss_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            lexicon_path = base / 'corpus/production/lexicon.json'
            lexicon = read(lexicon_path)
            record = next(record for record in lexicon['records']
                          if record['entry_id'] == 'es:entry-02745')
            record['english'] = {}
            record['gloss_overrides'] = {}
            write(lexicon_path, lexicon)

            requirements = read(base / 'corpus/requirements.json')
            rules = read(base / 'corpus/production/rules.json')
            templates = read(base / 'corpus/production/templates.json')
            strict = expand_production_entry(deepcopy(record), requirements, rules, templates)
            self.assertFalse(any(cell['categoryId'] == 'es:present' and
                                 cell.get('subjectId') == 'es:yo'
                                 for cell in strict['candidate']['detail']['cells']))
            self.assertTrue(strict['unresolved'])

            representative_path = base / 'corpus/lean/representative.json'
            lean.build_representative_manifest(
                ('es:entry-02745',), inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                path=representative_path)
            lean.bundle_lean(
                base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                representative_path=representative_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            payload = read(base / 'bundle/es-entry-02745.json')
            cells = {cell['useId']: cell for cell in payload['detail']['cells']}
            meanings = payload['content']['cells']
            present = cells['es:use-001']
            self.assertEqual(['me debato'], present['realization']['alternatives'])
            self.assertEqual([], meanings[present['id']]['glosses'])
            self.assertEqual(279, len(payload['detail']['cells']))
            absence = next(cell for cell in cells.values()
                           if cell['categoryId'] == 'es:present' and
                           not cell.get('subjectId') and
                           meanings[cell['id']].get('absenceExplanation'))
            self.assertEqual({'kind': 'absence'}, absence['realization'])

    def test_representative_generation_drops_llover_figurative_sentinel(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            lexicon_path = base / 'corpus/production/lexicon.json'
            lexicon = read(lexicon_path)
            record = next(record for record in lexicon['records']
                          if record['entry_id'] == 'es:entry-06457')
            record['english'] = {}
            record['gloss_overrides'] = {}
            write(lexicon_path, lexicon)

            requirements = read(base / 'corpus/requirements.json')
            rules = read(base / 'corpus/production/rules.json')
            templates = read(base / 'corpus/production/templates.json')
            strict = expand_production_entry(deepcopy(record), requirements, rules, templates)
            self.assertFalse(any(cell['categoryId'] == 'es:present' and
                                 cell.get('subjectId') == 'es:yo'
                                 for cell in strict['candidate']['detail']['cells']))
            self.assertTrue(strict['unresolved'])

            manifest = read(manifest_path)
            manifest['entries'] = [entry for entry in manifest['entries']
                                   if entry['id'] != 'es:entry-06457']
            write(manifest_path, manifest)
            representative_path = base / 'corpus/lean/representative.json'
            lean.build_representative_manifest(
                ('es:entry-06457',), inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                path=representative_path)
            lean.bundle_lean(
                base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                representative_path=representative_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')

            payload = read(base / 'bundle/es-entry-06457.json')
            meanings = payload['content']['cells']
            personal = next(cell for cell in payload['detail']['cells']
                            if cell['categoryId'] == 'es:present' and
                            cell.get('subjectId') == 'es:yo' and
                            cell.get('profileId') == 'es:european')
            self.assertEqual(['lluevo'], personal['realization']['alternatives'])
            self.assertEqual([], meanings[personal['id']]['glosses'])
            weather = next(cell for cell in payload['detail']['cells']
                           if cell['categoryId'] == 'es:present' and
                           not cell.get('subjectId'))
            self.assertEqual(['llueve'], weather['realization']['alternatives'])
            self.assertEqual(['it rains'], meanings[weather['id']]['glosses'])
            raw = (base / 'bundle/es-entry-06457.json').read_text()
            self.assertNotIn(MISSING_GLOSS, raw)
            self.assertNotIn('lean-missing-gloss', raw)

    def test_representative_generation_does_not_replace_pinned_preserved_content(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            representative_path = base / 'corpus/lean/representative.json'
            representative = read(representative_path)
            pinned = next(entry for entry in read(manifest_path)['entries']
                          if entry['id'] == 'es:entry-09157')
            representative['entries'].append({**pinned,
                'candidateHash': '0' * 64,
                'cases': ['irregular'],
                'provenance': {**pinned['provenance'], 'preserved': False}})
            write(representative_path, representative)
            lean.bundle_lean(
                base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                representative_path=representative_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            payload = read(base / 'bundle/es-entry-09157.json')
            self.assertEqual(pinned['candidateHash'], fingerprint({
                'detail': payload['detail'], 'contents': [payload['content']] }))
            self.assertTrue(payload['provenance']['preserved'])
            self.assertEqual(len(REPRESENTATIVE_IDS), read(base / 'bundle/manifest.json')['generatedEntries'])

    def test_representative_generation_leaves_unsupported_cells_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            lexicon_path = base / 'corpus/production/lexicon.json'
            lexicon = read(lexicon_path)
            record = next(record for record in lexicon['records']
                          if record['entry_id'] == 'es:entry-05698')
            record['paradigm'] = 'source-attested'
            record['forms'].pop('future')
            write(lexicon_path, lexicon)
            representative_path = base / 'corpus/lean/representative.json'
            lean.build_representative_manifest(
                ('es:entry-05698',), inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                path=representative_path)
            lean.bundle_lean(
                base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                representative_path=representative_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            payload = read(base / 'bundle/es-entry-05698.json')
            self.assertFalse(any(cell['categoryId'] == 'es:future' and cell.get('subjectId')
                                 for cell in payload['detail']['cells']))
            self.assertTrue(any(cell['categoryId'] == 'es:present'
                                for cell in payload['detail']['cells']))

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
                lean.bundle_lean(
                    base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                    representative_path=base / 'corpus/lean/representative.json',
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
                lean.bundle_lean(
                    base / 'corpus/production', base / 'bundle', manifest_path=manifest_path,
                    representative_path=base / 'corpus/lean/representative.json',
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
                self.assertEqual('lean-representative', receipt['mode'])
                self.assertFalse((base / 'corpus/production/review-evidence').exists())
            manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-representative', manifest['packaging'])
            self.assertEqual(len(PRESERVED_IDS), manifest['preservedEntries'])
            self.assertEqual(len(REPRESENTATIVE_IDS), manifest['generatedEntries'])

    def test_prepare_rebuilds_when_partial_expansion_code_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            destination = base / 'src/linguistic/production'
            code_root = base / 'code'
            self.assertIn('tooling/production/partial.py', prepare_module.CODE_INPUTS)
            for name in prepare_module.CODE_INPUTS:
                target = code_root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.CODE_ROOT', code_root),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        wraps=lean.bundle_lean) as bundle):
                prepare()
                first = read(destination / 'preparation.json')['inputHash']
                self.assertEqual(1, bundle.call_count)
                partial_path = code_root / 'tooling/production/partial.py'
                partial_path.write_text(partial_path.read_text() + '\n# changed\n')
                prepare()
                second = read(destination / 'preparation.json')['inputHash']
                self.assertEqual(2, bundle.call_count)
                self.assertNotEqual(first, second)

    def test_prepare_ignores_unrelated_concurrent_production_files(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            destination = base / 'src/linguistic/production'
            live = base / 'corpus/production/highest-frequency'
            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        wraps=lean.bundle_lean) as bundle):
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
