"""Replacement runner seam: complete accounting and conservative acceptance."""
from pathlib import Path
import tempfile
import shutil
import unittest
from tooling.corpus.common import write, read, fingerprint
from tooling.benchmark.runner import run, evaluate, input_units, CHECKERS
from tooling.benchmark.review import prepare, ingest

ROOT = Path(__file__).resolve().parents[2]


class BenchmarkTests(unittest.TestCase):
    def test_runner_rejects_reduced_sample_before_expansion(self):
        with tempfile.TemporaryDirectory() as directory:
            inputs = Path(directory) / 'inputs'
            write(inputs / 'sample.json', {'entries': []})
            with self.assertRaisesRegex(ValueError, '100 distinct'):
                run(inputs, Path(directory) / 'output', ROOT / 'corpus/inventory.json',
                    ROOT / 'corpus/requirements.json')

    def test_offline_runner_accounts_for_every_attempt_and_rebuilds_identically(self):
        with tempfile.TemporaryDirectory() as directory:
            inputs = Path(directory) / 'inputs'
            inputs.mkdir()
            for name in ('sample', 'lexicon', 'rules', 'templates'):
                shutil.copyfile(ROOT / 'corpus/benchmark' / (name + '.json'), inputs / (name + '.json'))
            lexicon = read(inputs / 'lexicon.json')
            # Synthetic applicability decision exercises the complete offline contract.
            record = next(r for r in lexicon['records'] if r['lemma'] == 'hablar')
            record['impersonal'] = {'kind': 'absence', 'explanation': 'Synthetic test restriction.'}
            write(inputs / 'lexicon.json', lexicon)
            paths = [Path(directory) / name for name in ('first', 'second')]
            reports = [run(inputs, path, ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json') for path in paths]
            self.assertEqual(reports[0], reports[1])
            self.assertEqual(100, len(reports[0]['entries']))
            self.assertEqual(27900, sum(row['requiredCells'] for row in reports[0]['entries']))
            row = next(r for r in reports[0]['entries'] if r['lemma'] == 'hablar')
            self.assertEqual(279, row['renderedCells'])
            self.assertEqual([], row['mechanicalErrors'])
            self.assertEqual(279, len(row['dependencies']['cells']))
            self.assertFalse(row['accepted'])
            self.assertFalse(reports[0]['usage']['complete'])
            for first in paths[0].rglob('*.json'):
                self.assertEqual(first.read_bytes(), (paths[1] / first.relative_to(paths[0])).read_bytes())


    def test_runner_withholds_unbound_review_claims(self):
        with tempfile.TemporaryDirectory() as directory:
            inputs = Path(directory) / 'inputs'
            inputs.mkdir()
            for name in ('sample', 'lexicon', 'rules', 'templates'):
                shutil.copyfile(ROOT / 'corpus/benchmark' / (name + '.json'), inputs / (name + '.json'))
            record = read(inputs / 'lexicon.json')['records'][0]
            units = input_units(record, read(inputs / 'rules.json'), read(inputs / 'templates.json'), read(ROOT / 'corpus/requirements.json'))
            # A handwritten pass with no retained job/response binding is not review evidence.
            receipts = [{'unit': unit, 'inputHash': digest, 'provider': provider,
                         'model': model, 'effort': effort, 'verdict': 'pass'}
                        for unit, digest in units.items() for provider, (model, effort) in CHECKERS.items()]
            write(inputs / 'reviews.json', receipts)
            report = run(inputs, Path(directory) / 'output', ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json')
            self.assertFalse(report['entries'][0]['linguisticReview']['passed'])


    def test_shared_input_change_rebuilds_outputs_and_invalidates_saved_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            inputs = Path(directory) / 'inputs'
            inputs.mkdir()
            for name in ('sample', 'lexicon', 'rules', 'templates'):
                shutil.copyfile(ROOT / 'corpus/benchmark' / (name + '.json'), inputs / (name + '.json'))
            jobs = Path(directory) / 'jobs'
            prepare(inputs, jobs, ROOT / 'corpus/requirements.json')
            receipts = []
            for path in jobs.glob('*.json'):
                if path.name == 'plan.json':
                    continue
                job = read(path)
                # Synthetic checker responses validate version binding, not language quality.
                response = {'model': job['model'], 'rows': [{**unit, 'verdict': 'pass', 'reason': 'Synthetic test decision'} for unit in job['units']]}
                receipts.extend(ingest(job, response))
                write(inputs / 'review-evidence' / (fingerprint(job) + '.job.json'), job)
                write(inputs / 'review-evidence' / (fingerprint(response) + '.response.json'), response)
            write(inputs / 'reviews.json', receipts)
            attempts = sorted({(r['jobHash'], r['responseHash']) for r in receipts})
            synthetic_usage = [{'id': 'initial-' + str(index), 'jobHash': job, 'responseHash': response,
                                'category': 'checking', 'inputTokens': 1, 'outputTokens': 1, 'estimatedCostUSD': 0}
                               for index, (job, response) in enumerate(attempts)]
            synthetic_usage.append({'id': 'failed-attempt', 'category': 'failure', 'inputTokens': 30, 'outputTokens': 17, 'estimatedCostUSD': 0.01})
            write(inputs / 'usage.json', synthetic_usage)
            before = run(inputs, Path(directory) / 'before', ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json')
            self.assertTrue(all(row['linguisticReview']['passed'] for row in before['entries']))
            failed_job = read(jobs / 'openai-01.json')
            failed_response = {'model': failed_job['model'], 'rows': [{**unit, 'verdict': 'fail' if index == 0 else 'pass', 'reason': 'Synthetic later disagreement'} for index, unit in enumerate(failed_job['units'])]}
            receipts.extend(ingest(failed_job, failed_response))
            write(inputs / 'review-evidence' / (fingerprint(failed_response) + '.response.json'), failed_response)
            write(inputs / 'reviews.json', receipts)
            reevaluated = evaluate(inputs, Path(directory) / 'before', ROOT / 'corpus/benchmark/evaluation/reference-key.json')
            self.assertFalse(reevaluated['entries'][0]['linguisticReview']['passed'])
            self.assertTrue(reevaluated['entries'][0]['linguisticReview']['disputes'])
            self.assertEqual([{'jobHash': fingerprint(failed_job), 'responseHash': fingerprint(failed_response)}], reevaluated['usage']['unaccountedReviewAttempts'])
            self.assertFalse(reevaluated['usage']['complete'])

            rules = read(inputs / 'rules.json')
            rules['regular']['regular-ar']['present'][0] = 'INVALID_ENDING'
            write(inputs / 'rules.json', rules)
            after = run(inputs, Path(directory) / 'after', ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json')
            self.assertTrue(all(not row['linguisticReview']['passed'] and row['linguisticReview']['stale'] for row in after['entries']))
            self.assertTrue(all(a['inputs']['shared:rules'] != b['inputs']['shared:rules'] for a, b in zip(before['entries'], after['entries'])))
            first = next(r for r in before['entries'] if r['lemma'] == 'hablar')
            second = next(r for r in after['entries'] if r['lemma'] == 'hablar')
            self.assertNotEqual(first['candidateHash'], second['candidateHash'])
            self.assertTrue(after['usage']['unaccountedReviewAttempts'])
            self.assertFalse(after['usage']['complete'])
            self.assertEqual(47 + 2 * len(attempts), after['usage']['recurringTokens'])
            self.assertIsNone(after['usage']['recurringTokensPerAccepted'])
            self.assertFalse(after['scaleGatePassed'])
            refreshed = Path(directory) / 'refreshed'
            prepare(inputs, refreshed, ROOT / 'corpus/requirements.json')
            for provider in CHECKERS:
                job = read(refreshed / (provider + '-00.json'))
                response = {'model': job['model'], 'rows': [{**unit, 'verdict': 'pass', 'reason': 'Synthetic shared refresh'} for unit in job['units']]}
                receipts.extend(ingest(job, response))
                write(inputs / 'review-evidence' / (fingerprint(job) + '.job.json'), job)
                write(inputs / 'review-evidence' / (fingerprint(response) + '.response.json'), response)
            write(inputs / 'reviews.json', receipts)
            partially_refreshed = run(inputs, Path(directory) / 'partially-refreshed', ROOT / 'corpus/inventory.json', ROOT / 'corpus/requirements.json')
            self.assertTrue(all(not row['linguisticReview']['passed'] for row in partially_refreshed['entries']))
            with self.assertRaisesRegex(ValueError, 'Rebuild required'):
                evaluate(inputs, Path(directory) / 'before', ROOT / 'corpus/benchmark/evaluation/reference-key.json')



if __name__ == '__main__':
    unittest.main()
