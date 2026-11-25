"""Synthetic fixtures test policy mechanics; no linguistic approval is implied."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tooling.corpus.common import canonical, fingerprint, read
from tooling.corpus.inventory import build_definition, cell_id
from tooling.corpus.jobs import prepare, run_metadata, receipts_from, extract, send
from tooling.corpus.reviews import acceptance, empty_ledger
from tooling.corpus.release import assemble, package, verify
from tooling.corpus.validation import bindings, validate_candidate

ROOT = Path(__file__).resolve().parents[2]
ENTRY = {'id': 'es:entry-00001', 'lemma': 'hablar'}


def fixture(entry=ENTRY):
    cells, meanings = [], {}
    for use in build_definition()['requiredUses']:
        identity = cell_id(entry['id'], use['useId'])
        cells.append({'id': identity, **use, 'realization': {'kind': 'forms', 'alternatives': ['synthetic-form']}})
        meanings[identity] = {'glosses': ['synthetic meaning']}
    return {'detail': {'schemaVersion': 1, 'entryId': entry['id'], 'cells': cells},
            'contents': [{'schemaVersion': 1, 'entryId': entry['id'], 'userLanguage': 'en', 'cells': meanings}]}


def approved(entry, candidate):
    ledger = empty_ledger()
    for job in prepare(entry, 'review', candidate, review_output_tokens=8192):
        run = run_metadata(job, {})
        answer = {'rows': [[t, 'pass', 'pass', 'pass', ''] for t in job['targets'][1:]],
                  'eligibility': [entry['id'], 'pass', '']}
        ledger['runs'].append(run)
        ledger['receipts'] += receipts_from(job, answer, run)
    return ledger


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.candidate = fixture()
        self.ledger = approved(ENTRY, self.candidate)

    def test_eligibility_prompt_version_preserves_strict_historical_reviews(self):
        from tooling.corpus.jobs import LEGACY_REVIEW, REVIEW
        self.assertNotEqual(fingerprint(LEGACY_REVIEW), fingerprint(REVIEW))
        historical = copy.deepcopy(self.ledger)
        for run in historical['runs']:
            run['promptHash'] = fingerprint(LEGACY_REVIEW)
        self.assertTrue(acceptance(ENTRY, self.candidate, historical)['accepted'])
        job = prepare(ENTRY, 'review', self.candidate)[0]
        run = run_metadata(job, {})
        answer = {'rows': [[t, 'pass', 'pass', 'pass', ''] for t in job['targets'][1:]],
                  'eligibility': [ENTRY['id'], 'eligible', 'Valid lemma']}
        with self.assertRaisesRegex(ValueError, 'Invalid verdict'):
            receipts_from(job, answer, run)
        historical['runs'][0]['promptHash'] = fingerprint('unrecognized')
        with self.assertRaisesRegex(ValueError, 'Unrecognized review prompt'):
            acceptance(ENTRY, self.candidate, historical)

    def test_saved_coverage_artifacts_match_tooling(self):
        from tooling.corpus.inventory import requirements
        self.assertEqual(build_definition(), read(ROOT / 'corpus/build-definition.json'))
        self.assertEqual(requirements(), read(ROOT / 'corpus/requirements.json'))

    def test_independent_coverage(self):
        build = build_definition()
        self.assertEqual(23, len(build['categories']))
        self.assertEqual(279, len(build['requiredUses']))
        self.assertEqual(279, len({u['useId'] for u in build['requiredUses']}))
        self.assertEqual(16, sum('subjectId' not in u and 'profileId' not in u and u['categoryId'] not in ['es:infinitive', 'es:gerund', 'es:participle', 'es:compound-infinitive', 'es:compound-gerund'] for u in build['requiredUses']))
        self.assertEqual(8, len(build['presets'][0]['categoryIds']))
        self.assertEqual(20, len(build['presets'][1]['categoryIds']))
        self.assertEqual([], validate_candidate(ENTRY, self.candidate))

    def test_two_models_and_generation_is_not_approval(self):
        self.assertTrue(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])
        job = prepare(ENTRY, 'generate')[0]
        run = run_metadata(job, {})
        self.ledger['runs'].append(run)
        self.ledger['receipts'][0]['runId'] = run['id']
        with self.assertRaisesRegex(ValueError, 'Generation'):
            acceptance(ENTRY, self.candidate, self.ledger)

    def test_missing_cells_and_bad_reference(self):
        self.candidate['detail']['cells'].pop()
        self.candidate['detail']['cells'][0]['subjectId'] = 'es:unknown'
        failures = validate_candidate(ENTRY, self.candidate)
        self.assertGreaterEqual(len(failures), 3)
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])

    def test_partial_validation_reports_unexpected_cell_ids_without_key_error(self):
        extra = copy.deepcopy(self.candidate['detail']['cells'][0])
        extra['useId'] = 'es:use-999'
        extra['id'] = cell_id(ENTRY['id'], extra['useId'])
        self.candidate['detail']['cells'].append(extra)
        self.candidate['contents'][0]['cells'][extra['id']] = {'glosses': ['synthetic meaning']}
        failures = validate_candidate(ENTRY, self.candidate, complete=False, require_gloss=False)
        self.assertTrue(failures)
        self.assertTrue(any('Extra required cells' in failure['reason'] for failure in failures))
        self.assertFalse(any('KeyError' in failure['reason'] for failure in failures))

    def test_absence_requires_explanation(self):
        cell = self.candidate['detail']['cells'][0]
        cell['realization'] = {'kind': 'absence'}
        meaning = self.candidate['contents'][0]['cells'][cell['id']]
        meaning['glosses'] = []
        self.assertTrue(validate_candidate(ENTRY, self.candidate))
        meaning['absenceExplanation'] = 'Synthetic impersonal restriction'
        self.assertEqual([], validate_candidate(ENTRY, self.candidate))
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])

    def test_alternatives_and_gloss_changes_invalidate_only_changed_cells(self):
        old = bindings(ENTRY, self.candidate)
        cell = self.candidate['detail']['cells'][0]
        cell['realization']['alternatives'].append('another form')
        new = bindings(ENTRY, self.candidate)
        self.assertEqual([cell['id']], [t for t in old if old[t] != new[t]])
        failures = acceptance(ENTRY, self.candidate, self.ledger)['failures']
        self.assertEqual(2, len(failures))
        self.assertEqual({cell['id']}, {f['target'] for f in failures})
        self.candidate['contents'][0]['cells'][self.candidate['detail']['cells'][1]['id']]['glosses'] = ['changed']
        self.assertEqual(4, len(acceptance(ENTRY, self.candidate, self.ledger)['failures']))

    def test_known_rule_error_invalidates_unchanged_affected_cells(self):
        receipt = self.ledger['receipts'][0]
        self.ledger['invalidations'].append({'runId': receipt['runId'], 'target': receipt['target'], 'reason': 'Known shared-rule error'})
        result = acceptance(ENTRY, self.candidate, self.ledger)
        self.assertFalse(result['accepted'])
        self.assertEqual(1, len(result['failures']))
        jobs = prepare(ENTRY, 'review', self.candidate, [receipt['target']], attempt='known-rule-recheck')
        self.assertEqual(2, len(jobs))
        self.assertEqual(2, len(jobs[0]['targets']))
        for job in jobs:
            run = run_metadata(job, {})
            answer = {'rows': [[receipt['target'], 'pass', 'pass', 'pass', '']],
                      'eligibility': [ENTRY['id'], 'pass', '']}
            self.ledger['runs'].append(run)
            self.ledger['receipts'] += receipts_from(job, answer, run)
        self.assertTrue(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])

    def test_failed_judgment_survives_later_pass(self):
        failed = self.ledger['receipts'][0]
        failed['verdicts']['meaning'] = 'fail'; failed['reason'] = 'Wrong meaning'
        another = copy.deepcopy(failed)
        run = copy.deepcopy(self.ledger['runs'][0]); run['id'] = 'later-run'
        another['runId'] = run['id']; another['verdicts']['meaning'] = 'pass'; another['reason'] = ''
        self.ledger['runs'].append(run); self.ledger['receipts'].append(another)
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])

    def test_malformed_and_missing_review_rows_fail(self):
        job = prepare(ENTRY, 'review', self.candidate)[0]
        run = run_metadata(job, {})
        for answer in [{'rows': [], 'eligibility': [ENTRY['id'], 'pass', '']},
                       {'rows': [['bad']], 'eligibility': [ENTRY['id'], 'pass', '']}]:
            with self.assertRaises(ValueError):
                receipts_from(job, answer, run)
        self.ledger['receipts'][0]['verdicts'].pop('forms')
        with self.assertRaisesRegex(ValueError, 'dimensions'):
            acceptance(ENTRY, self.candidate, self.ledger)

    def test_missing_checker_and_scoped_oneoff_or_standing_exceptions(self):
        failed = self.ledger['receipts'][0]
        failed['verdicts']['meaning'] = 'uncertain'; failed['reason'] = 'Ambiguous'
        target = failed['target']
        exception = {'id': 'exception-1', 'approvedBy': 'Cormac Bracken', 'rationale': 'Synthetic policy test',
                     'targets': [target], 'checks': ['review:openai'], 'standing': False, 'revoked': False,
                     'fingerprints': {target: failed['fingerprint']}}
        self.ledger['exceptions'].append(exception)
        result = acceptance(ENTRY, self.candidate, self.ledger)
        self.assertTrue(result['accepted']); self.assertEqual('exception', result['mode'])
        self.assertEqual('uncertain', failed['verdicts']['meaning'])
        self.candidate['detail']['cells'][0]['realization']['alternatives'] = ['changed']
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])
        exception['standing'] = True
        # The standing exception does not cover the other model's now-stale approval.
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])
        exception['checks'].append('review:umans')
        self.assertTrue(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])
        exception['revoked'] = True
        self.assertFalse(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])

    def test_blind_requests_and_pinned_models(self):
        job = prepare(ENTRY, 'review', self.candidate)[0]
        serialized = canonical(job).decode()
        for forbidden in ['generator', 'receipts', 'exceptions', 'invalidations', 'previous_response_id']:
            self.assertNotIn(forbidden, serialized)
        self.assertEqual('gpt-6.1-sol', job['body']['model'])
        self.ledger['runs'][0]['model'] = 'other-model'
        with self.assertRaisesRegex(ValueError, 'substitution'):
            acceptance(ENTRY, self.candidate, self.ledger)

    def test_incomplete_provider_response_not_approval(self):
        job = prepare(ENTRY, 'review', self.candidate)[0]
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            extract(job, {'status': 'incomplete'})
        job = prepare(ENTRY, 'generate')[0]
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            extract(job, {'model': job['body']['model'], 'choices': [{'finish_reason': 'length'}]})

    def test_paid_send_refuses_unapproved_or_missing_key_before_network(self):
        job = prepare(ENTRY, 'generate')[0]
        approval = {'approvedBy': 'Cormac Bracken', 'rationale': 'Synthetic only',
                    'jobs': {fingerprint(job): job['maxCostUSD']}, 'maxCostUSD': 1}
        with tempfile.TemporaryDirectory() as temp, patch.dict('os.environ', {}, clear=True):
            with patch('tooling.corpus.credentials.umans_key', side_effect=ValueError('Umans key missing')):
                with self.assertRaisesRegex(ValueError, 'missing'):
                    send(job, approval, temp)
            self.assertEqual([], list(Path(temp).iterdir()))
            approval['jobs'] = {}
            with self.assertRaisesRegex(ValueError, 'Unapproved'):
                send(job, approval, temp)

    def test_budget_validation_and_exclusive_reservation(self):
        from io import BytesIO
        job = prepare(ENTRY, 'generate')[0]
        approval = {'approvedBy': 'Cormac Bracken', 'rationale': 'Synthetic transport test',
                    'jobs': {fingerprint(job): job['maxCostUSD']}, 'maxCostUSD': 1}
        with tempfile.TemporaryDirectory() as temp, patch.dict('os.environ', {'UMANS_API_KEY': 'fake-test-key'}, clear=True):
            with patch('urllib.request.build_opener') as opener:
                opener.return_value.open.return_value = BytesIO(b'{}')
                self.assertEqual({}, send(job, approval, temp))
                with self.assertRaises(FileExistsError):
                    send(job, approval, temp)
                self.assertEqual(1, opener.return_value.open.call_count)
            job['body']['max_completion_tokens'] *= 2
            with self.assertRaisesRegex(ValueError, 'cost'):
                send(job, approval, temp)

    def test_incomplete_languages_and_duplicate_cells_are_rejected(self):
        self.candidate['contents'][0]['userLanguage'] = 'fr'
        self.assertTrue(validate_candidate(ENTRY, self.candidate))
        self.candidate = fixture()
        self.candidate['detail']['cells'].append(copy.deepcopy(self.candidate['detail']['cells'][0]))
        self.assertTrue(validate_candidate(ENTRY, self.candidate))
        with self.assertRaisesRegex(ValueError, 'structural'):
            prepare(ENTRY, 'review', self.candidate)

    def test_changed_review_rule_requires_fresh_reviews(self):
        self.ledger['runs'][0]['requirementsHash'] = 'old-requirements'
        with self.assertRaisesRegex(ValueError, 'Requirements changed'):
            acceptance(ENTRY, self.candidate, self.ledger)

    def test_existing_account_checker_uses_isolated_codex_login(self):
        from tooling.corpus.account import command, parse_events, run
        job = prepare(ENTRY, 'review', self.candidate)[0]
        self.assertEqual('codex-cli://chatgpt', job['endpoint'])
        self.assertEqual('existing-account-allowance', job['billingMode'])
        self.assertEqual(0, job['maxCostUSD'])  # No API-dollar reservation; account quota still applies.
        with tempfile.TemporaryDirectory() as temp:
            args = command(job, temp)
            self.assertIn('--ignore-user-config', args)
            self.assertIn('--ephemeral', args)
            self.assertIn('forced_login_method="chatgpt"', args)
            self.assertIn('shell_tool', args)
            self.assertNotIn('OPENAI_API_KEY', ' '.join(args))
        events = '\n'.join(json.dumps(e) for e in [
            {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': '{"rows":[]}' }},
            {'type': 'turn.completed', 'usage': {'output_tokens': 10}}])
        self.assertEqual('{"rows":[]}', parse_events(events)[0])
        with patch('tooling.corpus.account.subprocess.run') as execute:
            execute.return_value.returncode = 0; execute.return_value.stdout = events
            response = run(job)
            self.assertEqual('codex-cli-chatgpt', response['transport'])
            self.assertEqual('gpt-6.1-sol', response['requestedModel'])
        tool_event = json.dumps({'type': 'item.completed', 'item': {'type': 'command_execution'}})
        with self.assertRaisesRegex(ValueError, 'Tool use'):
            parse_events(events + '\n' + tool_event)

    def test_chunked_generation_assembles_full_independent_coverage(self):
        from tooling.corpus.generation import assemble_fragments
        jobs = prepare(ENTRY, 'generate')
        self.assertEqual(5, len(jobs))
        fragments = []
        for job in jobs:
            ids = set(job['targets'][1:])
            candidate = copy.deepcopy(self.candidate)
            candidate['detail']['cells'] = [c for c in candidate['detail']['cells'] if c['id'] in ids]
            for pack in candidate['contents']:
                pack['cells'] = {k: v for k, v in pack['cells'].items() if k in ids}
            fragments.append({'job': job, 'candidate': candidate})
        result = assemble_fragments(ENTRY, fragments)
        self.assertEqual(self.candidate, result)
        with self.assertRaisesRegex(ValueError, 'Missing required'):
            assemble_fragments(ENTRY, fragments[:-1])
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            assemble_fragments(ENTRY, fragments + [fragments[0]])
        fragments[0]['candidate']['detail']['cells'][0]['subjectId'] = 'es:wrong'
        with self.assertRaisesRegex(ValueError, 'Malformed'):
            assemble_fragments(ENTRY, fragments)

    def test_flat_generation_envelope_repair_is_lossless_and_auditable(self):
        from tooling.corpus.generation import normalize_envelope
        flat = {**self.candidate['detail'], 'contents': self.candidate['contents']}
        original = copy.deepcopy(flat)
        normalized, operations = normalize_envelope(flat)
        self.assertEqual(self.candidate, normalized)
        self.assertEqual(original, flat)
        self.assertEqual(fingerprint(flat), operations[0]['inputHash'])
        self.assertEqual(fingerprint(normalized), operations[0]['outputHash'])
        bad = {**flat, 'unexpected': 'must not be silently dropped'}
        self.assertEqual((bad, []), normalize_envelope(bad))

    def test_generation_json_envelope_recovery_never_relaxes_review_parsing(self):
        from tooling.corpus.generation import extract_generation
        job = prepare(ENTRY, 'generate')[0]
        detail = json.dumps(self.candidate['detail'])
        examples = [detail + ',"contents":' + json.dumps(self.candidate['contents']) + '}',
                    detail + '\n' + json.dumps(self.candidate['contents'][0])]
        for text in examples:
            response = {'model': job['body']['model'], 'choices': [{'finish_reason': 'stop', 'message': {'content': text}}]}
            with self.assertRaises(json.JSONDecodeError):
                extract(job, response)
            normalized, operations = extract_generation(job, response)
            self.assertEqual(self.candidate, normalized)
            self.assertEqual(fingerprint(text), operations[0]['inputTextHash'])
            self.assertEqual(fingerprint(normalized), operations[0]['outputHash'])
        review_job = prepare(ENTRY, 'review', self.candidate)[0]
        with self.assertRaisesRegex(ValueError, 'cannot interpret reviews'):
            extract_generation(review_job, {})

    def test_scoped_correction_generation_keeps_feedback_out_of_reviews(self):
        from tooling.corpus.common import canonical
        targets = [cell['id'] for cell in self.candidate['detail']['cells'][:2]]
        feedback = {targets[0]: ['Synthetic failed grammatical meaning']}
        jobs = prepare(ENTRY, 'generate', self.candidate, selected=targets,
                       generation_provider='openai', feedback=feedback)
        self.assertEqual(1, len(jobs))
        payload = json.loads(jobs[0]['body']['messages'][1]['content'])
        self.assertEqual(targets, payload['cellIds'])
        self.assertEqual(feedback, payload['correctionFeedback'])
        self.assertEqual({}, jobs[0]['fingerprints'])
        with self.assertRaisesRegex(ValueError, 'cannot see'):
            prepare(ENTRY, 'review', self.candidate, selected=targets, feedback=feedback)
        with self.assertRaisesRegex(ValueError, 'Unknown changed'):
            prepare(ENTRY, 'generate', selected=['es:unknown'])

    def test_larger_output_budget_preserves_earlier_approved_review_runs(self):
        from tooling.corpus.reviews import validate_run
        jobs = prepare(ENTRY, 'review', self.candidate, review_output_tokens=32768)
        umans = next(j for j in jobs if j['provider'] == 'umans')
        self.assertEqual(32768, umans['body']['max_completion_tokens'])
        validate_run(run_metadata(umans, {}))
        default = next(j for j in prepare(ENTRY, 'review', self.candidate) if j['provider'] == 'umans')
        self.assertEqual(32768, default['body']['max_completion_tokens'])
        self.assertTrue(acceptance(ENTRY, self.candidate, self.ledger)['accepted'])
        with self.assertRaisesRegex(ValueError, 'cap'):
            prepare(ENTRY, 'review', self.candidate, review_output_tokens=100)

    def test_gpt_generation_uses_the_approved_account_and_does_not_supply_reviews(self):
        from tooling.corpus.account import run
        job = prepare(ENTRY, 'generate', generation_provider='openai')[0]
        self.assertEqual('generate', job['role'])
        self.assertEqual('gpt-6.1-sol', job['body']['model'])
        self.assertEqual('codex-cli://chatgpt', job['endpoint'])
        self.assertEqual(0, job['maxCostUSD'])
        events = '\n'.join(json.dumps(e) for e in [
            {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': json.dumps(self.candidate)}},
            {'type': 'turn.completed', 'usage': {'output_tokens': 100}}])
        with patch('tooling.corpus.account.subprocess.run') as execute:
            execute.return_value.returncode = 0; execute.return_value.stdout = events
            response = run(job)
            self.assertEqual(self.candidate, extract(job, response))
            self.assertEqual(900, execute.call_args.kwargs['timeout'])
        metadata = run_metadata(job, response, self.candidate)
        self.assertEqual('generate', metadata['role'])

    def test_umans_local_key_file_is_read_as_data_without_executing_it(self):
        from tooling.corpus.credentials import umans_key
        with tempfile.TemporaryDirectory() as temp, patch.dict('os.environ', {}, clear=True):
            path = Path(temp) / '.env'
            path.write_text('Umans: sk-synthetic_test_key_12345\n')
            self.assertEqual('sk-synthetic_test_key_12345', umans_key([path]))
            path.write_text('UMANS_API_KEY="sk-synthetic_test_key_12345"\n')
            self.assertEqual('sk-synthetic_test_key_12345', umans_key([path]))
            path.write_text('UMANS_API_KEY=$(touch /tmp/should-not-run)\n')
            with self.assertRaisesRegex(ValueError, 'Invalid'):
                umans_key([path])
            path.write_text('Two: sk-synthetic_test_key_12345 sk-another_test_key_12345')
            with self.assertRaisesRegex(ValueError, 'Ambiguous'):
                umans_key([path])

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'bad.json'; path.write_text('{"a":1,"a":2}')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                read(path)

    def test_repackaging_accepted_saved_artifacts_and_tamper_detection(self):
        inventory = read(ROOT / 'corpus/inventory.json')
        entry = inventory['entries'][0]
        candidate = fixture(entry); ledger = approved(entry, candidate)
        candidates = {entry['id']: candidate}
        with self.assertRaisesRegex(ValueError, 'Reduced coverage'):
            assemble(inventory, candidates, ledger)
        ledger['omissions'].append({'approvedBy': 'Cormac Bracken', 'rationale': 'Synthetic test only',
            'inventoryHash': fingerprint(inventory), 'entryIds': [e['id'] for e in inventory['entries'][1:]], 'revoked': False})
        first, audit = assemble(inventory, candidates, ledger)
        second, _ = assemble(inventory, candidates, ledger)
        self.assertEqual(canonical(first), canonical(second))
        self.assertNotIn('entries', first['manifest.json'])
        self.assertNotIn('receipts', canonical(first).decode())
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'runtime'
            package(inventory, candidates, ledger, output, Path(temp) / 'audit.json')
            verify(inventory, candidates, ledger, output)
            (output / 'catalogue.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'changed'):
                verify(inventory, candidates, ledger, output)


if __name__ == '__main__':
    unittest.main()
