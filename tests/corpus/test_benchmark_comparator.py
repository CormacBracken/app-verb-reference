"""Evaluator isolation tests: synthetic candidates are never benchmark results."""
import copy
from pathlib import Path
import unittest

from tooling.benchmark.compare import fault_detection, read_key, score, seed_fault


class ComparatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = read_key(Path(__file__).resolve().parents[2] / 'corpus/benchmark/evaluation/reference-key.json')
        cls.candidates = {}
        # A synthetic fixture tests comparator mechanics only. It provides no
        # evidence for generation quality, model reviews or benchmark acceptance.
        for entry in cls.key['entries']:
            cells, meanings = [], {}
            for case in entry['cases']:
                cell_id = entry['entryId'] + ':' + case['useId']
                realization = {'kind': case.get('kind', 'forms')}
                if realization['kind'] == 'forms':
                    realization['alternatives'] = case.get('alternatives', ['figurative-personal-use'])
                cells.append({'id': cell_id, 'useId': case['useId'], 'realization': realization})
                meaning = {'glosses': ['I speak; eat; live; it rains']}
                if realization['kind'] == 'absence':
                    meaning = {'glosses': [], 'absenceExplanation': 'This entry has no subjectless impersonal use.'}
                meanings[cell_id] = meaning
            cls.candidates[entry['entryId']] = {'detail': {'cells': cells}, 'contents': [{'userLanguage': 'en', 'cells': meanings}]}

    def test_synthetic_reference_fixture_passes_assertions_but_never_approves_unresolved(self):
        result = score(self.candidates, self.key)
        self.assertEqual(result['totals']['failed'], 0)
        self.assertEqual(result['totals']['missing'], 0)
        self.assertEqual(result['totals']['accepted'], 0)
        self.assertEqual(result['totals']['attempted'], 100)

    def test_all_five_faults_detected_without_mutating_caller(self):
        before = copy.deepcopy(self.candidates)
        result = fault_detection(self.candidates, self.key)
        self.assertTrue(result['allDetected'], result)
        self.assertEqual(len(result['faults']), 5)
        self.assertEqual(before, self.candidates)

    def test_nonpassing_baseline_is_not_fault_detection(self):
        broken = seed_fault(self.candidates, 'incorrect-participle', self.key)
        row = next(row for row in fault_detection(broken, self.key)['faults'] if row['fault'] == 'incorrect-participle')
        self.assertFalse(row['detected'])
        self.assertEqual(row['status'], 'baseline-target-not-passing')

    def test_missing_candidate_retains_denominator(self):
        result = score({}, self.key)
        self.assertEqual(result['totals']['attempted'], 100)
        self.assertEqual(result['totals']['accepted'], 0)
        self.assertEqual(result['totals']['missing'], sum(len(entry['cases']) for entry in self.key['entries']))

    def test_refuses_unfrozen_key(self):
        key = {**self.key, 'frozen': False}
        with self.assertRaises(ValueError):
            score({}, key)


if __name__ == '__main__':
    unittest.main()
