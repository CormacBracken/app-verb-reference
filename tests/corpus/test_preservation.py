"""Preservation audit binds passed states to entry bytes and lean manifest hashes."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tooling.corpus.common import fingerprint, read, write
from tooling.production.preservation import audit_preservation, format_report


ROOT = Path(__file__).resolve().parents[2]


def candidate(identity):
    return {
        'detail': {'schemaVersion': 1, 'entryId': identity, 'cells': []},
        'contents': [{'schemaVersion': 1, 'entryId': identity,
                      'userLanguage': 'en', 'cells': {}}],
    }


def state(identity, digest, *, passed=True):
    return {
        'id': identity, 'status': 'usable' if passed else 'review-required',
        'usable': passed, 'candidateHash': digest,
        'review': {'passed': passed},
    }


def manifest_entry(identity, digest, *, preserved=False):
    return {
        'id': identity, 'lemma': identity.split('-')[-1], 'candidateHash': digest,
        'status': 'preserved' if preserved else 'generated',
        'provenance': {'origin': 'source' if preserved else 'generated',
                       'preserved': preserved},
    }


def run_cli(states, entries, full_path, pinned_path, expected_path=None):
    command = [sys.executable, '-m', 'tooling.production.preservation',
               '--states', str(states), '--entries', str(entries),
               '--full-manifest', str(full_path),
               '--preserved-manifest', str(pinned_path)]
    if expected_path is not None:
        command.extend(['--expected-approved-states', str(expected_path)])
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)


class PreservationAuditTests(unittest.TestCase):
    def fixtures(self, root):
        states, entries = root / 'states', root / 'entries'
        states.mkdir()
        entries.mkdir()
        passed = 'es:entry-00001'
        preserved = 'es:entry-00002'
        ignored = 'es:entry-00003'
        passed_entry, preserved_entry = candidate(passed), candidate(preserved)
        write(states / 'es-entry-00001.json', state(passed, fingerprint(passed_entry)))
        write(states / 'es-entry-00002.json',
              state(preserved, fingerprint(preserved_entry)))
        write(states / 'es-entry-00003.json',
              state(ignored, fingerprint(candidate(ignored)), passed=False))
        write(entries / 'es-entry-00001.json', passed_entry)
        write(entries / 'es-entry-00002.json', preserved_entry)
        full = {
            'schemaVersion': 1,
            'entries': [
                manifest_entry(passed, fingerprint(passed_entry)),
                manifest_entry(preserved, fingerprint(preserved_entry), preserved=True),
            ],
            'omitted': [],
            'coverage': {'includedEntries': 2, 'omittedEntries': 0},
        }
        pinned = {
            'schemaVersion': 1,
            'entries': [{
                'id': preserved, 'lemma': '00002',
                'candidateHash': fingerprint(preserved_entry),
                'provenance': {'origin': 'source', 'preserved': True},
            }],
        }
        expected_path = root / 'expected.json'
        write(expected_path, {'schemaVersion': 1, 'ids': [passed, preserved]})
        full_path, pinned_path = root / 'full.json', root / 'preserved.json'
        write(full_path, full)
        write(pinned_path, pinned)
        return states, entries, full_path, pinned_path, expected_path, full, pinned

    def test_complete_expected_set_matches_entries_manifest_and_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            self.assertEqual(2, result['passedStates'])
            self.assertEqual(1, result['ignoredStates'])
            self.assertEqual(2, result['entryHashesMatched'])
            self.assertEqual(2, result['manifestHashesMatched'])
            self.assertEqual(1, result['preservedWithPassedState'])
            self.assertTrue(result['completenessVerified'])
            self.assertTrue(result['ok'])
            self.assertEqual([], result['incomplete'])
            self.assertEqual([], result['mismatches'])
            report = format_report(result)
            self.assertIn('Completeness: expected approved-state set matched', report)
            self.assertIn('Mismatches: 0', report)
            self.assertIn('not a full-preservation finding', report)

    def test_missing_expected_set_is_incomplete_and_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, _, _, _ = self.fixtures(root)
            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path)
            self.assertFalse(result['completenessVerified'])
            self.assertFalse(result['ok'])
            self.assertIn('expected-approved-state-set-missing',
                          {item['kind'] for item in result['incomplete']})
            self.assertIn('NOT VERIFIED', format_report(result))
            completed = run_cli(states, entries, full_path, pinned_path)
            self.assertEqual(2, completed.returncode)
            self.assertIn('Completeness: NOT VERIFIED', completed.stdout)
            self.assertFalse(completed.stdout.lstrip().startswith('{'))

    def test_empty_states_against_expected_set_is_incomplete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            empty_states = root / 'empty-states'
            empty_states.mkdir()
            result = audit_preservation(
                states_dir=empty_states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            self.assertEqual(['es:entry-00001', 'es:entry-00002'],
                             result['missingExpectedPassedStates'])
            self.assertFalse(result['ok'])
            self.assertIn('Completeness: INCOMPLETE', format_report(result))
            completed = run_cli(empty_states, entries, full_path, pinned_path,
                                expected_path)
            self.assertEqual(2, completed.returncode)

    def test_pinned_entry_without_saved_state_and_entry_is_incomplete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            write(expected_path, {'schemaVersion': 1, 'ids': ['es:entry-00001']})
            (states / 'es-entry-00002.json').unlink()
            (entries / 'es-entry-00002.json').unlink()
            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            kinds = {item['kind'] for item in result['incomplete']}
            self.assertIn('preserved-without-saved-state', kinds)
            self.assertIn('preserved-without-saved-entry', kinds)
            self.assertEqual([], result['mismatches'])
            self.assertFalse(result['ok'])
            completed = run_cli(states, entries, full_path, pinned_path,
                                expected_path)
            self.assertEqual(2, completed.returncode)
            self.assertIn('without a saved entry', completed.stdout)

    def test_full_manifest_preserved_without_pin_fails_without_a_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, full, _ = \
                self.fixtures(root)
            unpinned = 'es:entry-00004'
            full['entries'].append(
                manifest_entry(unpinned, fingerprint(candidate(unpinned)), preserved=True))
            full['coverage']['includedEntries'] = len(full['entries'])
            write(full_path, full)
            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            self.assertIn({'id': unpinned, 'kind': 'preserved-not-pinned'},
                          result['mismatches'])
            self.assertFalse(result['ok'])
            completed = run_cli(states, entries, full_path, pinned_path,
                                expected_path)
            self.assertEqual(1, completed.returncode)
            self.assertIn(f'{unpinned}: preserved-not-pinned', completed.stdout)

    def test_changed_entry_manifest_and_pin_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, full, _ = \
                self.fixtures(root)
            changed_entry = 'es:entry-00001'
            changed = read(entries / 'es-entry-00001.json')
            changed['detail']['cells'] = [{'id': 'changed'}]
            write(entries / 'es-entry-00001.json', changed)

            changed_manifest = 'es:entry-00004'
            manifest_candidate = candidate(changed_manifest)
            write(states / 'es-entry-00004.json',
                  state(changed_manifest, fingerprint(manifest_candidate)))
            write(entries / 'es-entry-00004.json', manifest_candidate)
            full['entries'].append(manifest_entry(changed_manifest,
                                                 fingerprint(manifest_candidate)))
            full['entries'][-1]['candidateHash'] = '0' * 64
            full['entries'][1]['candidateHash'] = '1' * 64
            write(expected_path, {'schemaVersion': 1,
                                  'ids': [changed_entry, 'es:entry-00002',
                                          changed_manifest]})
            full['coverage']['includedEntries'] = len(full['entries'])
            write(full_path, full)

            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            kinds = {item['kind'] for item in result['mismatches']}
            self.assertIn('entry-hash', kinds)
            self.assertIn('manifest-hash', kinds)
            self.assertIn('preserved-manifest-hash', kinds)
            self.assertFalse(result['ok'])

    def test_unexpected_passed_state_is_a_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, full, _ = \
                self.fixtures(root)
            unexpected = 'es:entry-00005'
            unexpected_candidate = candidate(unexpected)
            write(states / 'es-entry-00005.json',
                  state(unexpected, fingerprint(unexpected_candidate)))
            write(entries / 'es-entry-00005.json', unexpected_candidate)
            full['entries'].append(manifest_entry(unexpected,
                                                 fingerprint(unexpected_candidate)))
            full['coverage']['includedEntries'] = len(full['entries'])
            write(full_path, full)
            result = audit_preservation(
                states_dir=states, entries_dir=entries,
                full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                expected_states_path=expected_path)
            self.assertIn({'id': unexpected, 'kind': 'unexpected-passed-state'},
                          result['mismatches'])
            self.assertFalse(result['completenessVerified'])
            self.assertFalse(result['ok'])

    def test_cli_reports_mismatch_as_text_not_raw_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            changed = read(entries / 'es-entry-00001.json')
            changed['detail']['cells'] = [{'id': 'changed'}]
            write(entries / 'es-entry-00001.json', changed)
            result = run_cli(states, entries, full_path, pinned_path, expected_path)
            self.assertEqual(1, result.returncode)
            self.assertIn('Mismatches: 1', result.stdout)
            self.assertIn('es:entry-00001: entry-hash', result.stdout)
            self.assertFalse(result.stdout.lstrip().startswith('{'))
            self.assertLess(len(result.stdout), 2000)

    def test_missing_saved_output_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            with self.assertRaisesRegex(ValueError, 'states directory is missing'):
                audit_preservation(
                    states_dir=root / 'absent', entries_dir=entries,
                    full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                    expected_states_path=expected_path)

    def test_empty_expected_set_is_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            states, entries, full_path, pinned_path, expected_path, _, _ = \
                self.fixtures(root)
            write(expected_path, {'schemaVersion': 1, 'ids': []})
            with self.assertRaisesRegex(ValueError, 'non-empty array'):
                audit_preservation(
                    states_dir=states, entries_dir=entries,
                    full_manifest_path=full_path, preserved_manifest_path=pinned_path,
                    expected_states_path=expected_path)


if __name__ == '__main__':
    unittest.main()
