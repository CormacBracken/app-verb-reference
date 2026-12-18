"""Lean packaging from preserved and representative entries, without review gates."""
from copy import deepcopy
import csv
import gzip
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tooling.corpus.common import fingerprint, read, write
from tooling.production import lean
from tooling.production import lean_forms
from tooling.production import lean_gaps
from tooling.production.compact import payload_from_compact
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


def bundle_entry(destination, identity):
    build = read(destination / 'build.json')
    number = read(destination / 'chunkIndex.json')[identity]
    entries = read(destination / 'chunks' / f'corpus-{number:03d}.vdata')['entries']
    return payload_from_compact(identity, entries[identity], build['requiredUses'])


def bundle_files(destination):
    return {path.relative_to(destination).as_posix(): path.read_bytes()
            for path in sorted(destination.rglob('*')) if path.is_file()}


def write_compact_entry(destination, identity, compact):
    number = read(destination / 'chunkIndex.json')[identity]
    path = destination / 'chunks' / f'corpus-{number:03d}.vdata'
    document = read(path)
    document['entries'][identity] = compact
    write(path, document)
    return document['entries'][identity]


class LeanPackagingTests(unittest.TestCase):
    def test_reviewed_decisions_match_csv_and_use_first_meaning(self):
        path = ROOT / 'docs/evidence/corpus/gloss-audit-hcf3-aligned.csv'
        with path.open(newline='', encoding='utf-8') as stream:
            rows = {row['verb']: row['likely correction'].strip()
                    for row in csv.DictReader(stream) if row['likely correction'].strip()}
        decisions = read(ROOT / 'corpus/lean/gloss-corrections.json')['entries']
        self.assertEqual(rows, {row['lemma']: row['short_meaning'] for row in decisions})
        for row in decisions:
            first = row['short_meaning'].split(';')[0].split(',')[0].strip()
            expected = 'have to' if first == 'must' else first.removeprefix('to ')
            self.assertEqual(expected, row['english']['base'], row['lemma'])
        english = {row['lemma']: row['english'] for row in decisions}
        self.assertEqual(('rain', 'rains', 'rained', 'rained', 'raining'),
                         tuple(english['llover'][key] for key in
                               ('base', 'third', 'past', 'participle', 'gerund')))
        self.assertEqual('teared up', english['lagrimear']['past'])
        self.assertEqual('occurred', english['suceder']['past'])
        self.assertEqual('ringed', english['anillar']['past'])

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
        # This fixture intentionally omits the production review overlay.
        lean.build_preserved_manifest(
            PRESERVED_IDS, inputs=production,
            inventory_path=root / 'corpus/inventory.json',
            requirements_path=root / 'corpus/requirements.json',
            path=root / 'corpus/lean/preserved.json')
        return root / 'corpus/lean/preserved.json'

    def full_corpus(self, root):
        """Copy expansion inputs and add one exact-match source form-only record."""
        manifest_path = self.corpus(root)
        inventory = read(root / 'corpus/inventory.json')
        matches = read(root / 'corpus/production/matches.json')
        match = next(entry for entry in matches['entries'] if entry['lemma'] == 'abacorar')
        form_only = {
            'schemaVersion': 1, 'version': lean.FORM_ONLY_VERSION,
            'inventoryHash': fingerprint(inventory),
            'sourceMatchesHash': fingerprint(matches),
            'definitionsHash': '0' * 64,
            'records': [{
                'entry_id': match['id'], 'lemma': 'abacorar',
                'version': lean.FORM_ONLY_VERSION, 'base_lemma': 'abacorar',
                'pronominal': False, 'paradigm': 'source-attested',
                'english': {}, 'senses': [], 'principal_parts': {},
                'forms': {
                    'present': {'yo': ['abacoro'], 'tu': ['abacoras'],
                                'vos': ['abacorás'], 'el': ['abacora']},
                    'infinitive': ['abacorar'], 'gerund': ['abacorando'],
                    'participle': ['abacorado'],
                    'compound-infinitive': ['haber abacorado'],
                    'compound-gerund': ['habiendo abacorado'],
                },
                'overrides': {}, 'gloss_overrides': {}, 'usage_restrictions': [],
                'status': 'lean_partial', 'unresolved': [],
                'provenance': {'kind': 'source_attested',
                               'source_id': 'conjugate-esp',
                               'source_version': '2.4.0'},
            }],
            'unavailable': [],
        }
        form_only_path = root / 'corpus/lean/form-only.json'
        write(form_only_path, form_only)
        full_path = root / 'corpus/lean/full.json'
        lean.build_full_manifest(
            inputs=root / 'corpus/production',
            inventory_path=root / 'corpus/inventory.json',
            requirements_path=root / 'corpus/requirements.json',
            preserved_path=manifest_path, form_only_path=form_only_path,
            path=full_path)
        return manifest_path, form_only_path, full_path

    def test_reviewed_meaning_and_english_forms_are_packaged(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            entry = next(item for item in read(full_path)['entries']
                         if item['lemma'] == 'abacorar')
            write(base / 'corpus/lean/gloss-corrections.json', {
                'schemaVersion': 1, 'entries': [{
                    'entry_id': entry['id'], 'lemma': entry['lemma'],
                    'short_meaning': 'to rain; to shower',
                    'english': {'base': 'rain', 'third': 'rains', 'past': 'rained',
                                'participle': 'rained', 'gerund': 'raining'},
                }],
            })
            lean.build_full_manifest(
                inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                preserved_path=manifest_path, form_only_path=form_only_path,
                path=full_path)
            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            self.assertEqual('to rain; to shower',
                             next(item['shortMeaning'] for item in catalogue
                                  if item['id'] == entry['id']))
            payload = bundle_entry(destination, entry['id'])
            self.assertTrue(payload['provenance']['meaning']['reviewedDecision'])
            present = next(cell for cell in payload['detail']['cells']
                           if cell.get('subjectId', '').endswith(':el') and
                           cell['categoryId'].endswith(':present'))
            self.assertEqual(['abacora'], present['realization']['alternatives'])
            self.assertEqual(['he/she rains'], payload['content']['cells'][present['id']]['glosses'])

    def test_reviewed_be_phrase_agrees_with_subject_and_reflexive(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            entry = next(item for item in read(full_path)['entries']
                         if item['lemma'] == 'abacorar')
            write(base / 'corpus/lean/gloss-corrections.json', {
                'schemaVersion': 1, 'entries': [{
                    'entry_id': entry['id'], 'lemma': entry['lemma'],
                    'short_meaning': 'to be proud of oneself',
                    'english': {'base': 'be proud of oneself', 'third': 'is proud of oneself',
                                'past': 'was proud of oneself',
                                'participle': 'been proud of oneself',
                                'gerund': 'being proud of oneself'},
                }],
            })
            lean.build_full_manifest(
                inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                preserved_path=manifest_path, form_only_path=form_only_path,
                path=full_path)
            destination = base / 'bundle'
            lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            payload = bundle_entry(destination, entry['id'])
            present = next(cell for cell in payload['detail']['cells']
                           if cell.get('subjectId', '').endswith(':yo') and
                           cell['categoryId'].endswith(':present'))
            self.assertEqual(['I am proud of myself'],
                             payload['content']['cells'][present['id']]['glosses'])

    def test_reviewed_negative_meaning_uses_do_support(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            entry = next(item for item in read(full_path)['entries']
                         if item['lemma'] == 'abacorar')
            write(base / 'corpus/lean/gloss-corrections.json', {
                'schemaVersion': 1, 'entries': [{
                    'entry_id': entry['id'], 'lemma': entry['lemma'],
                    'short_meaning': 'to not know',
                    'english': {'base': 'not know', 'third': 'does not know',
                                'past': 'did not know', 'participle': 'not known',
                                'gerund': 'not knowing'},
                }],
            })
            lean.build_full_manifest(
                inputs=base / 'corpus/production', inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                preserved_path=manifest_path, form_only_path=form_only_path, path=full_path)
            destination = base / 'bundle'
            lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            payload = bundle_entry(destination, entry['id'])
            present = next(cell for cell in payload['detail']['cells']
                           if cell.get('subjectId', '').endswith(':yo') and
                           cell['categoryId'].endswith(':present'))
            self.assertEqual(['I do not know'], payload['content']['cells'][present['id']]['glosses'])
            from tooling.benchmark.expand import _glosses
            templates = {'subjects': {'tu': 'you'},
                         'categories': {'negative-command': ['do not {base}!']}}
            self.assertEqual(['do not fail to know!'], _glosses(
                {'base': 'not know', 'third': 'does not know', 'past': 'did not know',
                 'participle': 'not known', 'gerund': 'not knowing'},
                'negative-command', 'tu', templates))

    def test_reviewed_exclusion_is_not_available_in_full_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            entry = next(item for item in read(full_path)['entries']
                         if item['lemma'] == 'abacorar')
            write(base / 'corpus/lean/excluded.json', {
                'schemaVersion': 1,
                'entries': [{'id': entry['id'], 'lemma': entry['lemma'],
                             'reason': 'excluded by reviewed gloss audit'}],
            })
            full = lean.build_full_manifest(
                inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                preserved_path=manifest_path, form_only_path=form_only_path,
                path=full_path)
            self.assertNotIn(entry['id'], {item['id'] for item in full['entries']})
            self.assertIn(entry['id'], {item['id'] for item in full['omitted']})
            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            self.assertNotIn(entry['id'], {item['id'] for item in catalogue})
            self.assertNotIn(entry['id'], read(destination / 'chunkIndex.json'))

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
                payload = bundle_entry(destination, item['id'])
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

    def test_full_bundle_includes_source_forms_explicit_omissions_and_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            inventory = read(base / 'corpus/inventory.json')
            requirements = read(base / 'corpus/requirements.json')
            full = read(full_path)
            selected_ids = set(PRESERVED_IDS) | set(REPRESENTATIVE_IDS)
            selected_ids.add(next(item['id'] for item in full['entries']
                                  if item['lemma'] == 'abacorar'))
            expected_order = [entry['id'] for entry in inventory['entries']
                              if entry['id'] in selected_ids]
            self.assertEqual(24, len(expected_order))
            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            self.assertEqual(expected_order, [entry['id'] for entry in catalogue])
            manifest = read(destination / 'manifest.json')
            coverage = read(destination / 'coverage.json')
            self.assertEqual('lean-full', manifest['packaging'])
            self.assertEqual(18, manifest['preservedEntries'])
            self.assertEqual(6, manifest['generatedEntries'])
            self.assertEqual(24, coverage['includedEntries'])
            self.assertEqual(len(inventory['entries']) - 24, coverage['omittedEntries'])
            self.assertEqual(len(inventory['entries']), coverage['expectedEntries'])
            self.assertEqual(len(inventory['entries']) * len(requirements['build']['requiredUses']),
                             coverage['expectedCells'])
            self.assertEqual(1, coverage['formOnlyEntries'])
            self.assertEqual(coverage['includedCells'],
                             coverage['formCells'] + coverage['absenceCells'])
            self.assertEqual(coverage['omittedEntries'],
                             sum(coverage['omissionReasons'].values()))
            omitted_ids = [item['id'] for item in full['omitted']]
            omitted_set = set(omitted_ids)
            self.assertEqual(set(entry['id'] for entry in inventory['entries']),
                             set(expected_order) | set(omitted_ids))
            self.assertEqual([entry['id'] for entry in inventory['entries']
                              if entry['id'] in omitted_set], omitted_ids)
            first_omitted = full['omitted'][0]
            self.assertNotIn(first_omitted['id'], read(destination / 'chunkIndex.json'))

            form_only_id = next(item['id'] for item in full['entries']
                                if item['lemma'] == 'abacorar')
            payload = bundle_entry(destination, form_only_id)
            self.assertTrue(payload['detail']['cells'])
            self.assertTrue(all(cell['realization']['kind'] == 'forms'
                                for cell in payload['detail']['cells']))
            self.assertTrue(all(not meaning['glosses']
                                for meaning in payload['content']['cells'].values()))
            present = next(cell for cell in payload['detail']['cells']
                           if cell['categoryId'] == 'es:present' and
                           cell.get('subjectId') == 'es:yo')
            self.assertEqual(['abacoro'], present['realization']['alternatives'])
            self.assertEqual('source', payload['provenance']['origin'])
            self.assertFalse(payload['provenance']['preserved'])
            self.assertNotIn('reviewSnapshotHash', (destination / 'manifest.json').read_text())
            report = lean.validate_lean_bundle(
                destination, inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            self.assertEqual('lean-full', report['packaging'])
            self.assertEqual(24, report['entries'])

    def gap_corpus(self, root):
        """Add one synthetic prefix-inferred gap record to the full fixture."""
        manifest_path, form_only_path, full_path = self.full_corpus(root)
        inventory = read(root / 'corpus/inventory.json')
        matches = read(root / 'corpus/production/matches.json')
        rules = read(root / 'corpus/production/rules.json')
        base = {
            'entry_id': 'es:synthetic-inventar', 'lemma': 'inventar',
            'version': 'test-source',
            'forms': {
                'present': {'yo': ['invento'], 'tu': ['inventas'], 'el': ['inventa'],
                            'nosotros': ['inventamos'], 'vosotros': ['inventáis'],
                            'ellos': ['inventan'], 'vos': ['inventás']},
                'preterite': {'yo': ['inventé'], 'tu': ['inventaste'],
                              'el': ['inventó'], 'nosotros': ['inventamos'],
                              'vosotros': ['inventasteis'], 'ellos': ['inventaron'],
                              'vos': ['inventaste']},
                'infinitive': ['inventar'], 'gerund': ['inventando'],
                'participle': ['inventado'],
            },
            'provenance': {'kind': 'source_attested', 'source_id': 'test-source'},
        }
        lexicon_path = root / 'corpus/production/lexicon.json'
        lexicon = read(lexicon_path)
        lexicon['records'].append(base)
        write(lexicon_path, lexicon)
        model = {
            'entry_id': 'es:synthetic-construir', 'lemma': 'construir',
            'version': lean.FORM_ONLY_VERSION,
            'forms': {
                'present': {'yo': ['construyo'], 'tu': ['construyes']},
                'preterite': {'yo': ['construí'], 'el': ['construyó']},
                'infinitive': ['construir'], 'gerund': ['construyendo'],
                'participle': ['construido'],
            },
            'provenance': {'kind': 'source_attested', 'source_id': 'test-source'},
        }
        form_only = read(form_only_path)
        form_only['records'].append(model)
        write(form_only_path, form_only)
        target = next(item for item in inventory['entries']
                      if item['lemma'] == 'reinventar')
        match = next(item for item in matches['entries'] if item['id'] == target['id'])
        self.assertEqual('source-gap', match['status'])
        record = lean_gaps.generate_record(
            target, {base['entry_id']: base}, {'inventar': base}, rules)
        model_record = lean_gaps.generate_record(
            {'id': 'es:synthetic-sustituir', 'lemma': 'sustituir', 'count': 1, 'line': 1},
            {model['entry_id']: model}, {'construir': model}, rules)
        gap_forms = {
            'schemaVersion': 1, 'version': lean.GAP_FORMS_VERSION,
            'inventoryHash': fingerprint(inventory),
            'sourceMatchesHash': fingerprint(matches),
            'rulesHash': fingerprint(rules),
            'reference': {'source_id': 'kaikki-Spanish-local',
                          'source_version': 'test', 'entries': 1,
                          'kinds': {'verb_head': 1},
                          'coverage': {'supportedCellRate': 1.0}},
            'methodCounts': {'prefix_inference': 1,
                             'irregular_family_inference': 1},
            'records': [record, model_record], 'unavailable': [],
        }
        gap_forms_path = root / 'corpus/lean/gap-forms.json'
        write(gap_forms_path, gap_forms)
        lean.build_full_manifest(
            inputs=root / 'corpus/production',
            inventory_path=root / 'corpus/inventory.json',
            requirements_path=root / 'corpus/requirements.json',
            preserved_path=manifest_path, form_only_path=form_only_path,
            gap_forms_path=gap_forms_path, path=full_path)
        return (manifest_path, form_only_path, full_path, gap_forms_path,
                target, gap_forms)

    def test_full_bundle_includes_inferred_gaps_with_truthful_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (manifest_path, form_only_path, full_path, gap_forms_path,
             target, gap_forms) = self.gap_corpus(base)
            full = read(full_path)
            inventory = read(base / 'corpus/inventory.json')
            selected = next(item for item in full['entries']
                            if item['id'] == target['id'])
            self.assertEqual('generated', selected['status'])
            self.assertEqual('prefix_inference', selected['provenance']['kind'])
            self.assertEqual('generated', selected['provenance']['origin'])
            self.assertIs(True, selected['provenance']['inferred'])
            self.assertFalse(selected['provenance']['preserved'])
            self.assertEqual(fingerprint(gap_forms), full['gapFormsHash'])
            self.assertEqual(1, full['coverage']['gapInferenceEntries'])
            self.assertNotIn(target['id'], {item['id'] for item in full['omitted']})
            self.assertEqual(len(inventory['entries']) - 25, len(full['omitted']))

            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path,
                gap_forms_path=gap_forms_path)
            self.assertEqual(25, len(catalogue))
            payload = bundle_entry(destination, target['id'])
            self.assertEqual({
                'kind': 'prefix_inference', 'origin': 'generated',
                'inferred': True, 'preserved': False,
            }, payload['provenance'])
            present = next(cell for cell in payload['detail']['cells']
                           if cell['categoryId'] == 'es:present' and
                           cell.get('subjectId') == 'es:yo')
            self.assertEqual(['reinvento'], present['realization']['alternatives'])
            self.assertTrue(all(not meaning['glosses']
                                for meaning in payload['content']['cells'].values()))
            package_manifest = read(destination / 'manifest.json')
            self.assertEqual(fingerprint(gap_forms),
                             package_manifest['gapFormManifestHash'])
            coverage = read(destination / 'coverage.json')
            self.assertEqual(1, coverage['gapInferenceEntries'])
            report = lean.validate_lean_bundle(
                destination, inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            self.assertEqual('lean-full', report['packaging'])
            self.assertEqual(25, report['entries'])

    def test_full_bundle_rejects_tampered_gap_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (manifest_path, form_only_path, full_path, gap_forms_path,
             target, gap_forms) = self.gap_corpus(base)
            forged = deepcopy(gap_forms)
            forged['records'][0]['forms']['present']['yo'] = ['inventado']
            write(gap_forms_path, forged)
            destination = base / 'bundle'
            with self.assertRaisesRegex(ValueError, 'inferred gap forms changed'):
                lean.bundle_lean(
                    base / 'corpus/production', destination, manifest_path=manifest_path,
                    representative_path=base / 'corpus/lean/representative.json',
                    inventory_path=base / 'corpus/inventory.json',
                    requirements_path=base / 'corpus/requirements.json',
                    full_path=full_path, form_only_path=form_only_path,
                    gap_forms_path=gap_forms_path)
            self.assertFalse(destination.exists())

    def test_full_bundle_rejects_stale_gap_base_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (manifest_path, form_only_path, full_path, gap_forms_path,
             _, _) = self.gap_corpus(base)
            lexicon_path = base / 'corpus/production/lexicon.json'
            lexicon = read(lexicon_path)
            source = next(record for record in lexicon['records']
                          if record['lemma'] == 'inventar')
            source['forms']['present']['yo'] = ['inventado']
            write(lexicon_path, lexicon)
            with self.assertRaisesRegex(ValueError, 'Inferred gap base forms changed'):
                lean.bundle_lean(
                    base / 'corpus/production', base / 'bundle',
                    manifest_path=manifest_path,
                    representative_path=base / 'corpus/lean/representative.json',
                    inventory_path=base / 'corpus/inventory.json',
                    requirements_path=base / 'corpus/requirements.json',
                    full_path=full_path, form_only_path=form_only_path,
                    gap_forms_path=gap_forms_path)

    def test_full_bundle_rejects_stale_gap_model_forms_from_form_only(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (manifest_path, form_only_path, full_path, gap_forms_path,
             _, _) = self.gap_corpus(base)
            form_only = read(form_only_path)
            model = next(record for record in form_only['records']
                         if record['lemma'] == 'construir')
            model['forms']['present']['yo'] = ['construyo-mal']
            write(form_only_path, form_only)
            full = read(full_path)
            full['formOnlyHash'] = fingerprint(form_only)
            write(full_path, full)
            with self.assertRaisesRegex(ValueError, 'Inferred gap model forms changed'):
                lean.bundle_lean(
                    base / 'corpus/production', base / 'bundle',
                    manifest_path=manifest_path,
                    representative_path=base / 'corpus/lean/representative.json',
                    inventory_path=base / 'corpus/inventory.json',
                    requirements_path=base / 'corpus/requirements.json',
                    full_path=full_path, form_only_path=form_only_path,
                    gap_forms_path=gap_forms_path)

    def test_full_bundle_requires_the_gap_path_referenced_by_the_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (manifest_path, form_only_path, full_path, _,
             _, _) = self.gap_corpus(base)
            arguments = {
                'manifest_path': manifest_path,
                'representative_path': base / 'corpus/lean/representative.json',
                'inventory_path': base / 'corpus/inventory.json',
                'requirements_path': base / 'corpus/requirements.json',
                'full_path': full_path,
                'form_only_path': form_only_path,
            }
            with self.assertRaisesRegex(ValueError,
                                        'references gap forms but no gap-form path'):
                lean.bundle_lean(base / 'corpus/production', base / 'bundle', **arguments)
            plain_full = read(full_path)
            del plain_full['gapFormsHash']
            write(full_path, plain_full)
            with self.assertRaisesRegex(ValueError,
                                        'does not reference the supplied gap forms'):
                lean.bundle_lean(base / 'corpus/production', base / 'bundle',
                                 gap_forms_path=base / 'corpus/lean/gap-forms.json',
                                 **arguments)

    def test_form_only_uses_nested_commands_participle_compounds_and_supplied_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            definitions_path = (root / 'corpus/sources/conjugate-esp/upstream/'
                                'src/data/definitions.json')
            definitions_path.parent.mkdir(parents=True)
            definitions = json.dumps({'reimprimir': 'reprint'}).encode()
            definitions_path.write_bytes(definitions)
            write(root / 'corpus/production/lexicon.json', {'records': []})
            write(root / 'corpus/inventory.json', {'entries': [{
                'count': 1, 'id': 'es:entry-08445', 'lemma': 'reimprimir', 'line': 1}]})
            write(root / 'corpus/production/matches.json', {'entries': [{
                'count': 1, 'id': 'es:entry-08445', 'lemma': 'reimprimir',
                'line': 1, 'status': 'exact-match'}]})

            def table(participle, affirmative, negative):
                return {
                    'Indicativo': {'Presente': [
                        'reimprimo', 'reimprimes', 'reimprime',
                        'reimprimimos', 'reimprimís', 'reimprimen']},
                    'Subjuntivo': {'Presente': [
                        'reimprima', 'reimprimas', 'reimprima',
                        'reimprimamos', 'reimprimáis', 'reimpriman']},
                    'Imperativo': {'Afirmativo': affirmative, 'Negativo': negative},
                    'Impersonal': {'Infinitivo': 'reimprimir', 'Gerundio': 'reimprimiendo',
                                   'Participio': participle},
                }

            primary = table(
                'reimprimido', ['', 'reimprime', 'reimprimí', 'reimprimamos',
                                'reimprimid', 'reimpriman'],
                ['', 'reimprimas', 'reimprimás', 'reimprimamos',
                 'reimprimáis', 'reimpriman'])
            alternate = table(
                'reimpreso', ['', 'reimprime', 'reimprimí', 'reimprimamos',
                              'reimprimid', 'reimpriman'],
                ['', 'reimprimas', 'reimprimás', 'reimprimamos',
                 'reimprimáis', 'reimpriman'])
            voseo = table(
                'reimprimido', ['', 'reimprimí', '', '', '', ''],
                ['', 'reimprimás', '', '', '', ''])
            formal = table(
                'reimprimido', ['', 'reimprima', '', '', 'reimpriman', ''],
                ['', 'reimprima', '', '', 'reimpriman', ''])
            tables = {'reimprimir': {
                'castellano': [{'conjugation': primary}, {'conjugation': alternate}],
                'voseo': [{'conjugation': voseo}],
                'formal': [{'conjugation': formal}],
            }}
            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                document = lean_forms.build_form_only(
                    root=root, path=root / 'corpus/lean/form-only.json',
                    wiktionary={}, saved={}, drafts={})

            record = document['records'][0]
            self.assertEqual({
                'tu': ['reimprime'], 'vos': ['reimprimí'], 'usted': ['reimprima'],
                'nosotros': ['reimprimamos'], 'vosotros': ['reimprimid'],
                'ustedes': ['reimpriman']}, record['forms']['affirmative-command'])
            self.assertEqual({
                'tu': ['reimprimas'], 'vos': ['reimprimás'], 'usted': ['reimprima'],
                'nosotros': ['reimprimamos'], 'vosotros': ['reimprimáis'],
                'ustedes': ['reimpriman']}, record['forms']['negative-command'])
            self.assertEqual(['reimprimido', 'reimpreso'], record['forms']['participle'])
            self.assertEqual(['haber reimprimido', 'haber reimpreso'],
                             record['forms']['compound-infinitive'])
            self.assertEqual(['habiendo reimprimido', 'habiendo reimpreso'],
                             record['forms']['compound-gerund'])
            digest = hashlib.sha256(definitions).hexdigest()
            self.assertEqual(digest, record['provenance']['definitions_sha256'])
            self.assertEqual(digest, document['definitionsHash'])

    def test_form_only_maps_usted_and_ustedes_to_finite_third_person_forms(self):
        subjects = ('yo', 'tu', 'el', 'nosotros', 'vosotros', 'ellos')
        table = {'Imperativo': {'Afirmativo': [], 'Negativo': []},
                 'Impersonal': {}}
        for category, (mood, *keys) in lean_forms.FINITE.items():
            table.setdefault(mood, {})
            for key in keys:
                table[mood][key] = [f'{category}-{key}-{subject}' for subject in subjects]
        regions = {region: [{'conjugation': deepcopy(table)}]
                   for region in ('castellano', 'voseo', 'formal')}

        forms = lean_forms._forms(regions, 'probar')

        for category in lean_forms.FINITE:
            with self.subTest(category=category):
                self.assertEqual(forms[category]['el'], forms[category]['usted'])
                self.assertEqual(forms[category]['ellos'], forms[category]['ustedes'])

    def test_wiktionary_meanings_use_exact_lemma_senses_and_line_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'corpus/lexicon/sources/test.jsonl.gz'
            archive.parent.mkdir(parents=True)
            lines = [
                json.dumps({'word': 'reimprimir', 'pos': 'verb', 'senses': [
                    {'id': 'sense-1', 'glosses': ['to reprint']},
                    {'id': 'sense-2', 'glosses': ['inflection of reimprimir'],
                     'tags': ['form-of'], 'form_of': [{'word': 'reimprimir'}]},
                ]}) + '\n',
                json.dumps({'word': 'reimprime', 'pos': 'verb', 'senses': [
                    {'id': 'form', 'glosses': ['inflection of reimprimir'],
                     'form_of': [{'word': 'reimprimir'}]},
                ]}) + '\n',
                json.dumps({'word': 'reimprimir', 'pos': 'noun', 'senses': [
                    {'id': 'noun', 'glosses': ['reprint']},
                ]}) + '\n',
            ]
            with gzip.open(archive, 'wt', encoding='utf-8') as stream:
                stream.writelines(lines)
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            write(root / 'corpus/production/sources.json', {'sources': [{
                'id': 'kaikki-Spanish-local',
                'archive': {'path': 'corpus/lexicon/sources/test.jsonl.gz',
                            'sha256': digest},
            }]})
            meanings = lean_forms.read_wiktionary_meanings({'reimprimir'}, root=root)
            self.assertEqual(['to reprint'],
                             [sense['meaning'] for sense in meanings['reimprimir']['senses']])
            provenance = meanings['reimprimir']['provenance']
            self.assertEqual(digest, provenance['source_version'])
            self.assertEqual(1, provenance['entries'][0]['line'])
            self.assertEqual(hashlib.sha256(lines[0].encode()).hexdigest(),
                             provenance['entries'][0]['lineSha256'])

            archive.write_bytes(archive.read_bytes() + b'changed')
            with self.assertRaisesRegex(ValueError, 'archive changed'):
                lean_forms.read_wiktionary_meanings({'reimprimir'}, root=root)

    def form_only_root(self, root):
        definitions_path = (root / 'corpus/sources/conjugate-esp/upstream/'
                            'src/data/definitions.json')
        definitions_path.parent.mkdir(parents=True)
        definitions_path.write_text(json.dumps({'reimprimir': 'reprint'}))
        write(root / 'corpus/production/lexicon.json', {'records': []})
        write(root / 'corpus/inventory.json', {'entries': [{
            'count': 1, 'id': 'es:entry-08445', 'lemma': 'reimprimir', 'line': 1}]})
        write(root / 'corpus/production/matches.json', {'entries': [{
            'count': 1, 'id': 'es:entry-08445', 'lemma': 'reimprimir',
            'line': 1, 'status': 'exact-match'}]})
        table = {
            'Indicativo': {'Presente': [
                'reimprimo', 'reimprimes', 'reimprime', 'reimprimimos',
                'reimprimís', 'reimprimen']},
            'Subjuntivo': {'Presente': [
                'reimprima', 'reimprimas', 'reimprima', 'reimprimamos',
                'reimprimáis', 'reimpriman']},
            'Imperativo': {'Afirmativo': [
                '', 'reimprime', 'reimprima', 'reimprimamos', 'reimprimid',
                'reimpriman'], 'Negativo': [
                '', 'reimprimas', 'reimprima', 'reimprimamos', 'reimprimáis',
                'reimpriman']},
            'Impersonal': {'Infinitivo': 'reimprimir', 'Gerundio': 'reimprimiendo',
                           'Participio': 'reimprimido'},
        }
        tables = {'reimprimir': {
            'castellano': [{'conjugation': table}],
            'voseo': [{'conjugation': table}],
            'formal': [{'conjugation': table}],
        }}
        return definitions_path, tables

    def test_form_only_refuses_to_overwrite_pinned_output_when_archive_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.form_only_root(root)
            archive_path = 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz'
            write(root / 'corpus/production/sources.json', {'sources': [{
                'id': 'kaikki-Spanish-local',
                'archive': {'path': archive_path, 'sha256': 'a' * 64},
            }]})
            output = root / 'corpus/lean/form-only.json'
            output.parent.mkdir(parents=True)
            original = b'{"version":"pinned","records":[]}\n'
            output.write_bytes(original)

            with self.assertRaisesRegex(
                    FileNotFoundError,
                    'Kaikki/Wiktionary archive is missing.*Refusing to regenerate'):
                lean_forms.build_form_only(root=root, path=output)

            self.assertEqual(original, output.read_bytes())
            self.assertFalse((root / archive_path).exists())

    def test_form_only_fails_closed_on_missing_or_malformed_kaikki_registry(self):
        cases = (
            ('missing registry', None, 'source registry is missing'),
            ('invalid json', '{not json', 'invalid JSON'),
            ('missing sources list', {'sources': None},
             'must contain a "sources" list'),
            ('missing declaration', {'sources': []},
             "declaration 'kaikki-Spanish-local' is missing"),
            ('missing archive object',
             {'sources': [{'id': 'kaikki-Spanish-local'}]},
             'has no archive object'),
            ('non-relative archive path',
             {'sources': [{'id': 'kaikki-Spanish-local', 'archive': {
                 'path': '../kaikki.jsonl.gz', 'sha256': 'a' * 64}}]},
             'invalid non-relative archive path'),
            ('invalid sha256',
             {'sources': [{'id': 'kaikki-Spanish-local', 'archive': {
                 'path': 'corpus/lexicon/sources/kaikki.jsonl.gz',
                 'sha256': 'short'}}]},
             'invalid sha256'),
        )
        for label, registry, message in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.form_only_root(root)
                if registry is not None:
                    sources_path = root / 'corpus/production/sources.json'
                    if isinstance(registry, str):
                        sources_path.write_text(registry)
                    else:
                        write(sources_path, registry)
                output = root / 'corpus/lean/form-only.json'
                output.parent.mkdir(parents=True)
                original = b'{"version":"pinned","records":[]}\n'
                output.write_bytes(original)

                with self.assertRaisesRegex(lean_forms.SourceRegistryError, message):
                    lean_forms.build_form_only(root=root, path=output)

                self.assertEqual(original, output.read_bytes())

    def test_form_only_keeps_wiktionary_meaning_lexical_without_inventing_cell_glosses(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, tables = self.form_only_root(root)
            wiki = {'reimprimir': {
                'senses': [{'id': 'sense-1', 'meaning': 'to reprint'}],
                'provenance': {'kind': 'wiktionary', 'source_id': 'kaikki-Spanish-local',
                               'source_version': 'a' * 64,
                               'entries': [{'line': 1, 'lineSha256': 'b' * 64}]},
            }}
            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                document = lean_forms.build_form_only(
                    root=root, path=root / 'corpus/lean/form-only.json',
                    wiktionary=wiki, saved={}, drafts={})
            record = document['records'][0]
            self.assertFalse(record['english'])
            self.assertEqual('to reprint', record['short_meaning'])
            self.assertEqual('wiktionary', record['meaning_provenance']['shortMeaningSource'])
            self.assertEqual(1, document['meaningCoverage']['recordsWithShortMeaning'])
            candidate = lean._form_only_candidate(
                record, read(ROOT / 'corpus/requirements.json'),
                read(ROOT / 'corpus/production/templates.json'))
            self.assertTrue(candidate['detail']['cells'])
            self.assertTrue(all(not meaning['glosses']
                                for meaning in candidate['contents'][0]['cells'].values()))

    def test_form_only_uses_saved_five_forms_for_grammatical_glosses(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, tables = self.form_only_root(root)
            decisions = root / 'corpus/production/highest-frequency/batch-001-decisions.json'
            write(decisions, {'records': [{
                'entry_id': 'es:entry-08445', 'lemma': 'reimprimir',
                'english': {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                            'participle': 'reprinted', 'gerund': 'reprinting'},
                'senses': [{'id': 'core', 'meaning': 'to reprint'}],
                'usage_restrictions': ['Transitive'], 'unresolved': [],
            }]})
            saved = lean_forms.read_saved_decisions(root=root, sources=[decisions])
            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                document = lean_forms.build_form_only(
                    root=root, path=root / 'corpus/lean/form-only.json',
                    wiktionary={}, saved=saved, drafts={})
            record = document['records'][0]
            self.assertEqual('reprint', record['english']['base'])
            self.assertEqual('to reprint', record['short_meaning'])
            self.assertEqual(['Transitive'], record['usage_restrictions'])
            self.assertEqual('saved-decision',
                             record['meaning_provenance']['englishSource'])
            provenance = record['meaning_provenance']['savedDecision']
            self.assertEqual('corpus/production/highest-frequency/batch-001-decisions.json',
                             provenance['file'])
            self.assertEqual(hashlib.sha256(decisions.read_bytes()).hexdigest(),
                             provenance['sha256'])
            candidate = lean._form_only_candidate(
                record, read(ROOT / 'corpus/requirements.json'),
                read(ROOT / 'corpus/production/templates.json'))
            present = next(cell for cell in candidate['detail']['cells']
                           if cell['categoryId'] == 'es:present' and
                           cell.get('subjectId') == 'es:yo')
            self.assertEqual(['I reprint'],
                             candidate['contents'][0]['cells'][present['id']]['glosses'])
            hortative = next(cell for cell in candidate['detail']['cells']
                             if cell['categoryId'] == 'es:affirmative-command' and
                             cell.get('subjectId') == 'es:nosotros')
            self.assertEqual(['let us reprint!'],
                             candidate['contents'][0]['cells'][hortative['id']]['glosses'])

    def test_form_only_gloss_override_can_avoid_an_unnatural_progressive(self):
        requirements = read(ROOT / 'corpus/requirements.json')
        templates = read(ROOT / 'corpus/production/templates.json')
        use = next(item for item in requirements['build']['requiredUses']
                   if item['categoryId'] == 'es:imperfect' and
                   item.get('subjectId') == 'es:yo')
        record = {
            'entry_id': 'es:entry-08999',
            'forms': {'imperfect': {'yo': ['sabía']}},
            'english': {'base': 'know that something is the case',
                        'third': 'knows that something is the case',
                        'past': 'knew that something was the case',
                        'participle': 'known',
                        'gerund': 'knowing that something is the case'},
            'gloss_overrides': {
                use['useId']: ['I knew that something was the case',
                               'I used to know that something was the case'],
            },
        }
        candidate = lean._form_only_candidate(record, requirements, templates)
        cell = next(item for item in candidate['detail']['cells']
                    if item['useId'] == use['useId'])
        self.assertEqual(['sabía'], cell['realization']['alternatives'])
        self.assertEqual(
            ['I knew that something was the case',
             'I used to know that something was the case'],
            candidate['contents'][0]['cells'][cell['id']]['glosses'])

    def test_short_meaning_prefers_bounded_curated_value_over_all_senses(self):
        record = {
            'short_meaning': 'to reprint',
            'senses': [{'id': 'one', 'meaning': 'to print again'},
                       {'id': 'two', 'meaning': 'to reproduce a copy'}],
        }
        self.assertEqual('to reprint', lean._short_meaning(record))

    def test_short_meaning_bounds_legacy_fallback_but_preserves_curated_content(self):
        senses = [{'id': str(index), 'meaning': f'meaning {index}'}
                  for index in range(80)]
        legacy = {'senses': senses}
        bounded = lean._short_meaning(legacy)
        self.assertLessEqual(len(bounded), lean.SHORT_MEANING_LIMIT)
        self.assertTrue(bounded)
        self.assertFalse(bounded.endswith((' ', ';', ',')))

        curated = 'to ' + 'approved ' * 40
        self.assertGreater(len(curated.strip()), lean.SHORT_MEANING_LIMIT)
        self.assertEqual(curated.strip(),
                         lean._short_meaning({'short_meaning': curated, **legacy}))

    def test_saved_decisions_suppress_english_with_unresolved_or_restrictions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            decisions = root / 'corpus/production/highest-frequency/batch-001-decisions.json'
            english = {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                       'participle': 'reprinted', 'gerund': 'reprinting'}
            write(decisions, {'records': [
                {'entry_id': 'safe', 'lemma': 'safe', 'english': english,
                 'senses': [{'id': 'core', 'meaning': 'to reprint'}],
                 'usage_restrictions': [], 'unresolved': []},
                {'entry_id': 'unresolved', 'lemma': 'unresolved', 'english': english,
                 'senses': [{'id': 'core', 'meaning': 'provisional reprint'}],
                 'usage_restrictions': [],
                 'unresolved': ['Selected learner sense is provisional.']},
                {'entry_id': 'restricted', 'lemma': 'restricted', 'english': english,
                 'senses': [{'id': 'core', 'meaning': 'restricted reprint'}],
                 'usage_restrictions': ['Pronominal use only.'],
                 'unresolved': []},
                {'entry_id': 'benign', 'lemma': 'benign', 'english': english,
                 'senses': [{'id': 'core', 'meaning': 'benign reprint'}],
                 'usage_restrictions': ['Transitive'], 'unresolved': []},
                {'entry_id': 'mixed', 'lemma': 'mixed', 'english': english,
                 'senses': [{'id': 'core', 'meaning': 'mixed reprint'}],
                 'usage_restrictions': ['Transitive', 'Pronominal use only.'],
                 'unresolved': []},
            ]})
            saved = lean_forms.read_saved_decisions(root=root, sources=[decisions])
            self.assertEqual(english, saved['safe']['english'])
            self.assertEqual(english, saved['benign']['english'])
            self.assertEqual({}, saved['unresolved']['english'])
            self.assertEqual({}, saved['restricted']['english'])
            self.assertEqual({}, saved['mixed']['english'])
            self.assertEqual([{'id': 'core', 'meaning': 'provisional reprint'}],
                             saved['unresolved']['senses'])
            self.assertEqual([{'id': 'core', 'meaning': 'restricted reprint'}],
                             saved['restricted']['senses'])

    def test_saved_decisions_select_only_git_tracked_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / lean_forms.DECISIONS_DIR
            live.mkdir(parents=True)
            english = {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                       'participle': 'reprinted', 'gerund': 'reprinting'}
            tracked = live / 'batch-001-decisions.json'
            transient = live / 'resume-common-005-decisions.json'
            write(tracked, {'records': [{
                'entry_id': 'tracked', 'lemma': 'tracked', 'english': english,
                'senses': [{'id': 'core', 'meaning': 'durable reprint'}],
                'usage_restrictions': [], 'unresolved': [],
            }]})
            write(transient, {'records': [{
                'entry_id': 'transient', 'lemma': 'transient', 'english': english,
                'senses': [{'id': 'core', 'meaning': 'transient reprint'}],
                'usage_restrictions': [], 'unresolved': [],
            }]})
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            subprocess.run(('git', '-C', str(root), 'add',
                            str(tracked.relative_to(root))), check=True,
                           capture_output=True)

            self.assertEqual([tracked],
                             lean_forms.saved_decision_sources(root=root))
            saved = lean_forms.read_saved_decisions(root=root)
            self.assertEqual({'tracked'}, set(saved))
            self.assertEqual('corpus/production/highest-frequency/batch-001-decisions.json',
                             saved['tracked']['file'])

    def test_saved_decision_sources_fail_closed_when_git_is_unavailable_or_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / lean_forms.DECISIONS_DIR
            live.mkdir(parents=True)
            write(live / 'resume-common-005-decisions.json', {'records': []})
            failures = (
                FileNotFoundError('git executable missing'),
                subprocess.CalledProcessError(
                    128, ('git', 'ls-files'), stderr=b'fatal: not a git repository'),
            )
            for failure in failures:
                with self.subTest(failure=type(failure).__name__):
                    with patch('tooling.production.lean_forms.subprocess.run',
                               side_effect=failure):
                        with self.assertRaisesRegex(
                                lean_forms.DurableDecisionError,
                                'Cannot verify git-tracked decision sources.*git available'):
                            lean_forms.saved_decision_sources(root=root)
                        with self.assertRaisesRegex(
                                lean_forms.DurableDecisionError,
                                'Cannot verify git-tracked decision sources.*git available'):
                            lean_forms.read_saved_decisions(root=root)

    def test_saved_decision_sources_fail_when_tracked_file_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / lean_forms.DECISIONS_DIR
            live.mkdir(parents=True)
            tracked = live / 'batch-001-decisions.json'
            write(tracked, {'records': []})
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            subprocess.run(('git', '-C', str(root), 'add',
                            tracked.relative_to(root).as_posix()),
                           check=True, capture_output=True)
            tracked.unlink()

            for operation in (lean_forms.saved_decision_sources,
                              lean_forms.read_saved_decisions):
                with self.subTest(operation=operation.__name__):
                    with self.assertRaisesRegex(
                            lean_forms.DurableDecisionError,
                            'Tracked decision source.*missing from disk'):
                        operation(root=root)

    def test_saved_decisions_fail_on_unreadable_or_malformed_tracked_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / lean_forms.DECISIONS_DIR
            live.mkdir(parents=True)
            tracked = live / 'batch-001-decisions.json'
            write(tracked, {'records': []})
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            subprocess.run(('git', '-C', str(root), 'add',
                            tracked.relative_to(root).as_posix()),
                           check=True, capture_output=True)

            tracked.write_text('{not json')
            with self.assertRaisesRegex(
                    lean_forms.DurableDecisionError, 'malformed JSON'):
                lean_forms.read_saved_decisions(root=root)

            write(tracked, {'records': 'not-a-list'})
            with self.assertRaisesRegex(
                    lean_forms.DurableDecisionError,
                    'must contain a "records" list'):
                lean_forms.read_saved_decisions(root=root)

            with patch.object(Path, 'read_bytes',
                              side_effect=PermissionError('denied')):
                with self.assertRaisesRegex(
                        lean_forms.DurableDecisionError, 'unreadable'):
                    lean_forms.read_saved_decisions(root=root)

    def test_form_only_requires_tracked_or_explicit_automatic_draft_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, tables = self.form_only_root(root)
            draft_path = root / lean_forms.DRAFTS
            draft_path.parent.mkdir(parents=True)
            write(draft_path, {'records': [{
                'entry_id': 'es:entry-08445', 'lemma': 'reimprimir',
                'english': {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                            'participle': 'reprinted', 'gerund': 'reprinting'},
                'shortMeaning': 'to reprint', 'unresolved': [],
            }]})
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            output = root / 'corpus/lean/form-only.json'
            output.parent.mkdir(parents=True)
            original = b'{"version":"pinned","records":[]}\n'
            output.write_bytes(original)

            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                with self.assertRaisesRegex(
                        lean_forms.DurableDecisionError,
                        'draft decisions are untracked.*drafts= explicitly'):
                    lean_forms.build_form_only(
                        root=root, path=output, wiktionary={}, saved={})
                self.assertEqual(original, output.read_bytes())

                subprocess.run(('git', '-C', str(root), 'add',
                                draft_path.relative_to(root).as_posix()),
                               check=True, capture_output=True)
                document = lean_forms.build_form_only(
                    root=root, path=output, wiktionary={}, saved={})

            record = document['records'][0]
            self.assertEqual('reprint', record['english']['base'])
            self.assertEqual('umans-draft',
                             record['meaning_provenance']['englishSource'])

    def test_form_only_fails_when_tracked_automatic_draft_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draft_path = root / lean_forms.DRAFTS
            draft_path.parent.mkdir(parents=True)
            write(draft_path, {'records': []})
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            subprocess.run(('git', '-C', str(root), 'add',
                            draft_path.relative_to(root).as_posix()),
                           check=True, capture_output=True)
            draft_path.unlink()

            with self.assertRaisesRegex(
                    lean_forms.DurableDecisionError,
                    'Tracked draft decisions are missing from disk'):
                lean_forms.read_draft_decisions(root=root)

    def test_absent_untracked_and_explicit_draft_inputs_remain_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(('git', 'init', '-q', str(root)), check=True,
                           capture_output=True)
            self.assertEqual({}, lean_forms.read_draft_decisions(root=root))

            explicit = root / 'draft.json'
            write(explicit, {'records': [{
                'entry_id': 'es:entry-08445', 'lemma': 'reimprimir',
                'english': {'base': 'reprint', 'third': 'reprints',
                            'past': 'reprinted', 'participle': 'reprinted',
                            'gerund': 'reprinting'},
                'shortMeaning': 'to reprint', 'unresolved': [],
            }]})
            drafts = lean_forms.read_draft_decisions(explicit, root=root)
            self.assertEqual('reprint', drafts['es:entry-08445']['english']['base'])
            self.assertEqual({}, lean_forms.read_draft_decisions(
                root / 'absent-draft.json', root=root))

    def test_form_only_suppresses_caveated_english_and_keeps_short_meaning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, tables = self.form_only_root(root)
            decisions = root / 'corpus/production/highest-frequency/batch-001-decisions.json'
            write(decisions, {'records': [{
                'entry_id': 'es:entry-08445', 'lemma': 'reimprimir',
                'english': {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                            'participle': 'reprinted', 'gerund': 'reprinting'},
                'senses': [{'id': 'core', 'meaning': 'to reprint'}],
                'usage_restrictions': ['Selected sense remains restricted.'],
                'unresolved': ['Selected learner sense is provisional.'],
            }]})
            saved = lean_forms.read_saved_decisions(root=root, sources=[decisions])
            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                document = lean_forms.build_form_only(
                    root=root, path=root / 'corpus/lean/form-only.json',
                    wiktionary={}, saved=saved, drafts={})
            record = document['records'][0]
            self.assertFalse(record['english'])
            self.assertEqual('to reprint', record['short_meaning'])
            self.assertEqual(['Selected learner sense is provisional.'], record['unresolved'])
            self.assertEqual(['Selected sense remains restricted.'],
                             record['usage_restrictions'])
            self.assertIsNone(record['meaning_provenance']['englishSource'])
            candidate = lean._form_only_candidate(
                record, read(ROOT / 'corpus/requirements.json'),
                read(ROOT / 'corpus/production/templates.json'))
            self.assertTrue(all(not meaning['glosses']
                                for meaning in candidate['contents'][0]['cells'].values()))

    def test_form_only_ignores_draft_records_without_five_usable_english_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, tables = self.form_only_root(root)
            draft = {
                'entry_id': 'es:entry-08445', 'lemma': 'reimprimir',
                'english': {'base': 'reprint', 'third': 'reprints', 'past': 'reprinted',
                            'participle': 'reprinted'},
                'shortMeaning': 'to reprint', 'unresolved': ['incomplete draft'],
            }
            with patch('tooling.production.lean_forms._tables',
                       return_value={'tables': tables, 'errors': {}}):
                document = lean_forms.build_form_only(
                    root=root, path=root / 'corpus/lean/form-only.json',
                    wiktionary={}, saved={}, drafts={'es:entry-08445': draft})
            record = document['records'][0]
            self.assertFalse(record['english'])
            self.assertEqual('to reprint', record['short_meaning'])
            candidate = lean._form_only_candidate(
                record, read(ROOT / 'corpus/requirements.json'),
                read(ROOT / 'corpus/production/templates.json'))
            self.assertTrue(all(not meaning['glosses']
                                for meaning in candidate['contents'][0]['cells'].values()))

    def test_full_bundle_carries_short_meanings_and_saved_form_glosses(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            form_only = read(form_only_path)
            record = form_only['records'][0]
            record['english'] = {'base': 'corner', 'third': 'corners', 'past': 'cornered',
                                 'participle': 'cornered', 'gerund': 'cornering'}
            record['senses'] = [{'id': 'core', 'meaning': 'to corner'}]
            record['meaning_provenance'] = {'shortMeaningSource': 'saved-decision',
                                            'englishSource': 'saved-decision'}
            write(form_only_path, form_only)
            lean.build_full_manifest(
                inputs=base / 'corpus/production',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                preserved_path=manifest_path, form_only_path=form_only_path,
                path=full_path)
            destination = base / 'bundle'
            catalogue = lean.bundle_lean(
                base / 'corpus/production', destination, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json',
                full_path=full_path, form_only_path=form_only_path)
            catalogue_item = next(item for item in catalogue if item['id'] == record['entry_id'])
            self.assertEqual('to corner', catalogue_item['shortMeaning'])
            payload = bundle_entry(destination, record['entry_id'])
            present = next(cell for cell in payload['detail']['cells']
                           if cell['categoryId'] == 'es:present' and
                           cell.get('subjectId') == 'es:yo')
            self.assertEqual(['I corner'],
                             payload['content']['cells'][present['id']]['glosses'])

    def test_bundle_validation_failure_preserves_existing_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            destination = base / 'bundle'
            arguments = dict(
                manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')
            lean.bundle_lean(base / 'corpus/production', destination, **arguments)
            before = bundle_files(destination)
            with patch('tooling.production.lean.validate_lean_bundle',
                       side_effect=ValueError('staged validation failed')):
                with self.assertRaisesRegex(ValueError, 'staged validation failed'):
                    lean.bundle_lean(base / 'corpus/production', destination, **arguments)
            self.assertEqual(before, bundle_files(destination))

    def test_prepare_failure_preserves_existing_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            destination = base / 'src/linguistic/production'
            with patch('tooling.production.prepare.ROOT', base):
                prepare()
                before = bundle_files(destination)
                manifest_path = base / 'corpus/lean/preserved.json'
                manifest_path.write_text(manifest_path.read_text() + '\n')
                with patch('tooling.production.prepare.lean.bundle_lean',
                           side_effect=ValueError('staged validation failed')):
                    with self.assertRaisesRegex(ValueError, 'staged validation failed'):
                        prepare()
            self.assertEqual(before, bundle_files(destination))

    def test_lean_validator_rejects_duplicate_references_and_absence_contradictions(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path = self.corpus(base)
            source = base / 'bundle'
            lean.bundle_lean(
                base / 'corpus/production', source, manifest_path=manifest_path,
                representative_path=base / 'corpus/lean/representative.json',
                inventory_path=base / 'corpus/inventory.json',
                requirements_path=base / 'corpus/requirements.json')

            def refresh(destination, identity):
                payload = bundle_entry(destination, identity)
                manifest = read(destination / 'manifest.json')
                item = next(item for item in manifest['entries'] if item['id'] == identity)
                item['candidateHash'] = fingerprint({
                    'detail': payload['detail'], 'contents': [payload['content']]})
                write(destination / 'manifest.json', manifest)

            def duplicate(destination):
                catalogue = read(destination / 'catalogue.json')
                catalogue.append(deepcopy(catalogue[0]))
                write(destination / 'catalogue.json', catalogue)

            def changed_reference(destination):
                identity = 'es:entry-09157'
                number = read(destination / 'chunkIndex.json')[identity]
                path = destination / 'chunks' / f'corpus-{number:03d}.vdata'
                chunk = read(path)
                compact = deepcopy(chunk['entries'][identity])
                key = next(iter(compact['f']))
                compact['f']['999'] = compact['f'].pop(key)
                chunk['entries'][identity] = compact
                write(path, chunk)

            def absence_as_form(destination):
                identity = 'es:entry-02745'
                number = read(destination / 'chunkIndex.json')[identity]
                path = destination / 'chunks' / f'corpus-{number:03d}.vdata'
                chunk = read(path)
                compact = deepcopy(chunk['entries'][identity])
                position = compact['a'].pop(0)
                compact['f'][str(position)] = ['debate']
                chunk['entries'][identity] = compact
                write(path, chunk)

            def review_evidence(destination):
                manifest = read(destination / 'manifest.json')
                manifest['reviewSnapshotHash'] = 'retired'
                write(destination / 'manifest.json', manifest)

            cases = (
                ('duplicate', duplicate, 'Duplicate lean catalogue identity'),
                ('reference', changed_reference, 'Compact form index is out of range'),
                ('absence', absence_as_form, 'Absence explanations disagree with absences'),
                ('review', review_evidence, 'must not reference review evidence'),
            )
            for name, mutate, message in cases:
                with self.subTest(name=name):
                    destination = base / ('bad-' + name)
                    shutil.copytree(source, destination)
                    mutate(destination)
                    with self.assertRaisesRegex(ValueError, message):
                        lean.validate_lean_bundle(
                            destination, inventory_path=base / 'corpus/inventory.json',
                            requirements_path=base / 'corpus/requirements.json')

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
                'es:entry-06269': ('voy', 'vas', 'andá', 'I go'),
                'es:entry-05698': ('hablo', 'hablás', 'hablá', 'I speak'),
                'es:entry-10225': ('vivo', 'vivís', 'viví', 'I live'),
                'es:entry-02253': ('como', 'comés', 'comé', 'I eat'),
                'es:entry-02745': ('me debato', 'te debatís', 'debatite',
                                   'I struggle in making a decision'),
            }
            for identity, (first, voseo, command, gloss) in examples.items():
                payload = bundle_entry(destination, identity)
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
                if identity == 'es:entry-06269':
                    self.assertEqual(['you go'], meanings[regional['id']]['glosses'])
                else:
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
            payload = bundle_entry(base / 'bundle', 'es:entry-02745')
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

            payload = bundle_entry(base / 'bundle', 'es:entry-06457')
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
            raw = json.dumps(bundle_entry(base / 'bundle', 'es:entry-06457'), ensure_ascii=False)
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
            payload = bundle_entry(base / 'bundle', 'es:entry-09157')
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
            payload = bundle_entry(base / 'bundle', 'es:entry-05698')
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
                first = bundle_files(destination)
                prepare()
                self.assertEqual(first, bundle_files(destination))
                (destination / 'catalogue.json').write_text('broken')
                prepare()
                self.assertEqual(first, bundle_files(destination))
                receipt = read(destination / 'preparation.json')
                self.assertEqual('lean-representative', receipt['mode'])
                self.assertFalse((base / 'corpus/production/review-evidence').exists())
            manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-representative', manifest['packaging'])
            self.assertEqual(len(PRESERVED_IDS), manifest['preservedEntries'])
            self.assertEqual(len(REPRESENTATIVE_IDS), manifest['generatedEntries'])

    def test_prepare_passes_gap_forms_when_full_manifest_references_them(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            full_path = base / 'corpus/lean/full.json'
            form_only_path = base / 'corpus/lean/form-only.json'
            gap_forms_path = base / 'corpus/lean/gap-forms.json'
            write(full_path, {'schemaVersion': 1, 'gapFormsHash': 'a' * 64})
            write(form_only_path, {'schemaVersion': 1})
            write(gap_forms_path, {'schemaVersion': 1})
            destination = base / 'src/linguistic/production'

            def fake_bundle(inputs, output, **kwargs):
                self.assertEqual(full_path, kwargs['full_path'])
                self.assertEqual(form_only_path, kwargs['form_only_path'])
                self.assertEqual(gap_forms_path, kwargs['gap_forms_path'])
                output.mkdir(parents=True)
                write(output / 'catalogue.json', [])
                return []

            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        side_effect=fake_bundle)):
                prepare()
            self.assertEqual('lean-full', read(destination / 'preparation.json')['mode'])

    def test_prepare_handles_legacy_full_manifest_without_gap_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            destination = base / 'src/linguistic/production'
            self.assertNotIn('gapFormsHash', read(full_path))
            self.assertFalse((base / 'corpus/lean/gap-forms.json').exists())
            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        wraps=lean.bundle_lean) as bundle):
                prepare()
            kwargs = bundle.call_args.kwargs
            self.assertEqual(full_path, kwargs['full_path'])
            self.assertEqual(form_only_path, kwargs['form_only_path'])
            self.assertIsNone(kwargs['gap_forms_path'])
            self.assertEqual('lean-full', read(destination / 'preparation.json')['mode'])
            self.assertEqual('lean-full', read(destination / 'manifest.json')['packaging'])

    def test_prepare_ignores_unreferenced_gap_forms_for_legacy_full_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            manifest_path, form_only_path, full_path = self.full_corpus(base)
            gap_forms_path = base / 'corpus/lean/gap-forms.json'
            write(gap_forms_path, {'schemaVersion': 1, 'version': lean.GAP_FORMS_VERSION,
                                   'records': [], 'unavailable': []})
            destination = base / 'src/linguistic/production'
            self.assertNotIn('gapFormsHash', read(full_path))
            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        wraps=lean.bundle_lean) as bundle):
                prepare()
            kwargs = bundle.call_args.kwargs
            self.assertEqual(full_path, kwargs['full_path'])
            self.assertEqual(form_only_path, kwargs['form_only_path'])
            self.assertIsNone(kwargs['gap_forms_path'])
            manifest = read(destination / 'manifest.json')
            self.assertEqual('lean-full', manifest['packaging'])
            self.assertNotIn('gapFormManifestHash', manifest)

    def test_prepare_rebuilds_when_gap_forms_change(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            for name in ('form-only.json', 'gap-forms.json'):
                write(base / 'corpus/lean' / name, {'schemaVersion': 1})
            full_path = base / 'corpus/lean/full.json'
            write(full_path, {'schemaVersion': 1, 'gapFormsHash': 'a' * 64})
            destination = base / 'src/linguistic/production'

            def fake_bundle(inputs, output, **kwargs):
                output.mkdir(parents=True, exist_ok=True)
                write(output / 'catalogue.json', [])
                return []

            with (patch('tooling.production.prepare.ROOT', base),
                  patch('tooling.production.prepare.lean.bundle_lean',
                        side_effect=fake_bundle) as bundle):
                prepare()
                first = read(destination / 'preparation.json')['inputHash']
                self.assertEqual(1, bundle.call_count)

                write(base / 'corpus/lean/gap-forms.json',
                      {'schemaVersion': 1, 'records': []})
                prepare()
                second = read(destination / 'preparation.json')['inputHash']
                self.assertEqual(2, bundle.call_count)
                self.assertNotEqual(first, second)

    def test_prepare_fails_closed_when_gap_backed_full_manifest_loses_gap_forms(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.corpus(base)
            write(base / 'corpus/lean/full.json',
                  {'schemaVersion': 1, 'gapFormsHash': 'a' * 64})
            write(base / 'corpus/lean/form-only.json', {'schemaVersion': 1})
            destination = base / 'src/linguistic/production'
            destination.mkdir(parents=True)
            sentinel = destination / 'catalogue.json'
            sentinel.write_text('existing')
            with (patch('tooling.production.prepare.ROOT', base),
                  self.assertRaisesRegex(RuntimeError,
                                         'references missing gap forms')):
                prepare()
            self.assertEqual('existing', sentinel.read_text())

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
                first = bundle_files(destination)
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
                self.assertEqual(first, bundle_files(destination))

                manifest_path = base / 'corpus/lean/preserved.json'
                manifest_path.write_text(manifest_path.read_text() + '\n')
                prepare()
                self.assertEqual(2, bundle.call_count)


if __name__ == '__main__':
    unittest.main()
