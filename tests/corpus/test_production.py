"""Production runner seam: saved inputs become complete or visibly unresolved entries."""
from pathlib import Path
import copy
import shutil
import tempfile
import unittest
from unittest.mock import patch
import os
import stat
import subprocess
import sys

from tooling.corpus.common import read, write, fingerprint
from tooling.production.runner import bundle, run
from tooling.benchmark.runner import input_units

ROOT = Path(__file__).resolve().parents[2]


class ProductionTests(unittest.TestCase):
    def production_inputs(self, path):
        """Fixed original controls; full-corpus coverage is checked by the saved build."""
        source = ROOT / 'corpus/production'
        path.mkdir()
        for name in ('rules', 'templates', 'matches', 'sources'):
            shutil.copyfile(source / (name + '.json'), path / (name + '.json'))
        identities = {'es:entry-' + n for n in (
            '09734', '05700', '05698', '10225', '02253', '00879', '06457',
            '01828', '01525', '01588', '06797', '09922', '08871')}
        records = [r for r in read(source / 'lexicon.json')['records'] if r['entry_id'] in identities]
        self.assertEqual(13, len(records))
        write(path / 'lexicon.json', {'records': records})
        (path / 'review-evidence').mkdir()
        for artifact in (source / 'review-evidence').glob('*.json'):
            evidence = read(artifact)
            if evidence.get('paidReview'):
                continue
            evidence['decisions'] = [d for d in evidence.get('decisions', [])
                                     if d.get('unit', '').startswith('shared:') or
                                     d.get('unit') in {'lexical:' + i for i in identities}]
            if evidence['decisions']:
                write(path / 'review-evidence' / artifact.name, evidence)

    def inputs(self, path):
        path.mkdir()
        for name in ('rules', 'templates'):
            shutil.copyfile(ROOT / 'corpus/benchmark' / (name + '.json'), path / (name + '.json'))
        record = next(r for r in read(ROOT / 'corpus/benchmark/lexicon.json')['records'] if r['lemma'] == 'hablar')
        record['unresolved'] = []
        record['impersonal'] = {'kind': 'absence', 'explanation': 'Synthetic personal-use decision.'}
        write(path / 'lexicon.json', {'records': [record]})
        return record

    def test_batch_snapshot_matches_fresh_and_rejects_changed_receipts(self):
        from tooling.production.runner import validated_review_snapshot
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs = base / 'inputs'
            self.production_inputs(inputs)
            snapshot = validated_review_snapshot(inputs)
            batched = run(inputs, base / 'batched', review_snapshot=snapshot)
            fresh = run(inputs, base / 'fresh')
            self.assertEqual(batched['entries'], fresh['entries'])
            self.assertGreaterEqual(sum('review' in row for row in batched['entries']), 3)
            write(inputs / 'review-evidence' / 'invalid.json', {'reviewer': {}})
            with self.assertRaisesRegex(ValueError, 'changed'):
                run(inputs, base / 'batched', review_snapshot=snapshot)
            resumed = run(inputs, base / 'batched')
            fresh = run(inputs, base / 'fresh')
            self.assertEqual(resumed['entries'], fresh['entries'])
            self.assertTrue(any(row.get('review', {}).get('invalid') for row in resumed['entries']))

    def test_snapshot_rejects_dependency_changes_and_interrupted_run_resumes(self):
        from tooling.production import runner
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs, output = base / 'inputs', base / 'output'
            self.production_inputs(inputs)
            inventory = base / 'inventory.json'
            requirements = base / 'requirements.json'
            shutil.copyfile(ROOT / 'corpus/inventory.json', inventory)
            shutil.copyfile(ROOT / 'corpus/requirements.json', requirements)
            with patch.object(runner, 'review_records', wraps=runner.review_records) as load:
                snapshot = runner.validated_review_snapshot(inputs, inventory, requirements)
                report = run(inputs, output, inventory, requirements, review_snapshot=snapshot)
                self.assertEqual(load.call_count, 1)
            saved = output / 'unrelated.json'
            write(saved, {'keep': 'existing work'})
            for path in (inputs / 'sources.json', inputs / 'lexicon.json',
                         inputs / 'resolutions' / 'definition.json',
                         inputs / 'evidence-store' / 'objects' / 'object', inventory, requirements):
                original = path.read_bytes() if path.exists() else None
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((original or b'') + b' ')
                with self.assertRaisesRegex(ValueError, 'changed'):
                    run(inputs, output, inventory, requirements, review_snapshot=snapshot)
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)
            with patch.object(runner, 'save_state', side_effect=RuntimeError('interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                    run(inputs, output, inventory, requirements, review_snapshot=snapshot)
            resumed = run(inputs, output, inventory, requirements)
            self.assertEqual(report['entries'], resumed['entries'])
            self.assertEqual(read(saved), {'keep': 'existing work'})

    def test_receipt_change_during_run_rejects_report_and_resume_uses_fresh_review(self):
        from tooling.production import runner
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs, output = base / 'inputs', base / 'output'
            self.production_inputs(inputs)
            original_save = runner.save_state
            changed = False
            def change_receipt(path, row):
                nonlocal changed
                original_save(path, row)
                if not changed:
                    changed = True
                    write(inputs / 'review-evidence' / 'invalid.json', {'reviewer': {}})
            with patch.object(runner, 'save_state', side_effect=change_receipt):
                with self.assertRaisesRegex(ValueError, 'changed'):
                    run(inputs, output)
            self.assertFalse((output / 'report.json').exists())
            resumed = run(inputs, output)
            fresh = run(inputs, base / 'fresh')
            self.assertEqual(resumed['entries'], fresh['entries'])
            self.assertTrue(any(row.get('review', {}).get('invalid') for row in resumed['entries']))

    def test_scoped_resolution_holds_new_cohort_entries_until_membership_is_reviewed(self):
        from tooling.production.resolutions import save_resolution
        from tooling.production import enrichment as paid
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs, output = base/'inputs', base/'output'
            self.production_inputs(inputs)
            before = run(inputs, output)
            ready = [row for row in before['entries'] if row['usable']]
            self.assertGreaterEqual(len(ready), 3)
            member, future, unrelated = ready[:3]
            inventory = read(ROOT/'corpus/inventory.json')
            cohort = {'ticket':'fixture-cohort', 'firstPosition':2, 'lastPosition':5, 'count':4,
                      'members':[{'position':i+1, 'id':entry['id'], 'lemma':entry['lemma']}
                                 for i,entry in enumerate(inventory['entries'][1:5],1)]}
            self.assertEqual({'tener','hacer'}, {member['lemma'],future['lemma']})
            inventory_hash = before['inventoryHash']
            write(inputs/'cohorts.json', {'inventoryHash':inventory_hash, 'cohorts':[cohort]})
            archive = next(s['archive'] for s in read(inputs/'sources.json')['sources']
                           if s['id']=='kaikki-Spanish-local')
            source = {'archive':archive, 'entries':{member['lemma']:[{'jsonlLine':1,
                'lineSha256':'a'*64, 'sourceEntry':{'word':member['lemma'], 'pos':'verb',
                'senses':[{'id':'fixture-source', 'glosses':['selected sense']}]}}]}}
            definition = {'version':1, 'id':'scoped-hold', 'construction':'fixture',
                'scope':{'cohortTicket':'fixture-cohort', 'inventoryHash':inventory_hash,
                         'cohortHash':fingerprint(cohort)},
                'correction':{'status':'pending'}, 'dependencies':{},
                'sourceEvidence':[{'snapshot':source, 'lemma':member['lemma'], 'senseIds':['fixture-source']}],
                'cases':{'positive':[{'entry_id':member['id']}], 'boundary':[{'entry_id':unrelated['id']}]},
                'members':[{'entry_id':member['id'], 'inputHash':member['inputs']['lexical:'+member['id']],
                            'originalDisputes':[], 'membership':{'kind':'unknown'}, 'evidence':['source:0']}]}
            with patch.object(paid, '_pinned_dictionary', return_value=source):
                forged = copy.deepcopy(cohort)
                forged['members'][0]['id'] = unrelated['id']
                write(inputs/'cohorts.json', {'inventoryHash':inventory_hash, 'cohorts':[forged]})
                forged_definition = copy.deepcopy(definition)
                forged_definition['scope']['cohortHash'] = fingerprint(forged)
                with self.assertRaisesRegex(ValueError, 'cohort.*inventory'):
                    save_resolution(inputs, forged_definition)
                write(inputs/'cohorts.json', {'inventoryHash':inventory_hash, 'cohorts':[cohort]})
                save_resolution(inputs, definition)
                unscoped = copy.deepcopy(definition)
                del unscoped['scope']
                with self.assertRaisesRegex(ValueError, 'scope'):
                    save_resolution(inputs, unscoped, replace=True)
            after = run(inputs, output)
            rows = {row['id']:row for row in after['entries']}
            self.assertFalse(rows[member['id']]['usable'])
            self.assertFalse(rows[future['id']]['usable'])
            self.assertTrue(rows[future['id']]['review']['resolutionHolds'])
            self.assertTrue(rows[unrelated['id']]['usable'])
            changed_inventory = copy.deepcopy(inventory)
            changed_inventory['entries'][0]['id'] = 'es:entry-changed'
            write(base/'changed-inventory.json', changed_inventory)
            with self.assertRaisesRegex(ValueError, 'inventory binding'):
                run(inputs, output, inventory_path=base/'changed-inventory.json')
            cohort['members'].pop()
            cohort['count'] = 1
            write(inputs/'cohorts.json', {'inventoryHash':inventory_hash, 'cohorts':[cohort]})
            with self.assertRaisesRegex(ValueError, 'Changed resolution cohort binding'):
                run(inputs, output)

    def test_shared_correction_holds_ambiguous_members_without_changing_unrelated_readiness(self):
        from tooling.production.resolutions import save_resolution, decision_hash
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs, output = base/'inputs', base/'output'
            self.production_inputs(inputs)
            before = run(inputs,output)
            ready = [r for r in before['entries'] if r['usable']]
            self.assertGreaterEqual(len(ready),3)
            affected, boundary, unrelated = ready[:3]
            unit = 'lexical:'+affected['id']
            digest = affected['inputs'][unit]
            reviewer = {'kind':'account-subagent','model':'fixture-independent','effort':'low'}
            original = {'unit':unit,'inputHash':digest,'verdict':'dispute',
                        'reason':'Selected sense requires an explicit complement.',
                        'evidence':['saved selected source sense'],'construction':'required-object-complement'}
            write(inputs/'review-evidence/original-dispute.json',{'reviewer':reviewer,'decisions':[original]})
            archive = next(s['archive'] for s in read(inputs/'sources.json')['sources'] if s['id']=='kaikki-Spanish-local')
            source = {'archive':archive,'entries':{affected['lemma']:[{'jsonlLine':1,'lineSha256':'a'*64,
                'sourceEntry':{'word':affected['lemma'],'pos':'verb','senses':[{'id':'fixture-source','glosses':['selected sense with a required complement']}]}}]}}
            definition = {'version':1,'id':'complement','construction':'required-object-complement',
                'correction':{'scope':'Retain required arguments in all five English forms.'},
                'dependencies':{},'sourceEvidence':[{'snapshot':source,'lemma':affected['lemma'],'senseIds':['fixture-source']}],
                'cases':{'positive':[{'entry_id':affected['id']}],'boundary':[{'entry_id':boundary['id']}]},
                'members':[{'entry_id':affected['id'],'inputHash':digest,'originalDisputes':[decision_hash(original)],
                            'membership':{'kind':'unknown'},'evidence':['source:0']},
                           {'entry_id':boundary['id'],'inputHash':boundary['inputs']['lexical:'+boundary['id']],
                            'originalDisputes':[],'membership':{'kind':'boundary'},'evidence':['source:0']}]}
            from tooling.production import enrichment as paid
            with patch.object(paid,'_pinned_dictionary',return_value=source):
                saved = save_resolution(inputs,definition)
            rule = {'unit':'resolution:complement','inputHash':saved['resolutionHash'],'verdict':'pass',
                    'reason':'Positive and boundary evidence establish the shared argument rule.','evidence':['source:0']}
            write(inputs/'review-evidence/rule.json',{'reviewer':reviewer,'decisions':[rule]})
            boundary_review = {**rule,'unit':'membership:complement:'+boundary['id'],
                'inputHash':fingerprint({'resolutionHash':saved['resolutionHash'],'member':definition['members'][1]})}
            write(inputs/'review-evidence/boundary.json',{'reviewer':reviewer,'decisions':[boundary_review]})
            after = run(inputs,output)
            rows = {r['id']:r for r in after['entries']}
            self.assertFalse(rows[affected['id']]['usable'])
            self.assertTrue(rows[affected['id']]['review']['resolutionHolds'])
            self.assertTrue(rows[boundary['id']]['usable'])
            self.assertTrue(rows[unrelated['id']]['usable'])
            self.assertEqual(279,rows[affected['id']]['renderedCells'])
            lexicon = read(inputs/'lexicon.json')
            changed = next(record for record in lexicon['records'] if record['entry_id'] == boundary['id'])
            changed['usage_restrictions'].append('A changed selected-use restriction.')
            write(inputs/'lexicon.json', lexicon)
            requirements = read(ROOT/'corpus/requirements.json')
            digest = input_units(changed,read(inputs/'rules.json'),read(inputs/'templates.json'),requirements)['lexical:'+boundary['id']]
            lexical = {'unit':'lexical:'+boundary['id'], 'inputHash':digest, 'verdict':'pass',
                       'reason':'The changed lexical record was independently reviewed.', 'evidence':['selected source sense']}
            write(inputs/'review-evidence/changed-boundary-lexical.json', {'reviewer':reviewer, 'decisions':[lexical]})
            revised = {row['id']:row for row in run(inputs,output)['entries']}
            self.assertFalse(revised[boundary['id']]['usable'])
            self.assertTrue(revised[boundary['id']]['review']['resolutionHolds'])

    def test_packaging_rejects_malformed_payload_even_when_checkpoint_hash_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            report = run(base / 'inputs', base / 'output')
            row = next(r for r in report['entries'] if r['usable'])
            candidate_path = base / 'output/entries' / (row['id'].replace(':', '-') + '.json')
            candidate = read(candidate_path)
            candidate['detail']['schemaVersion'] = True
            write(candidate_path, candidate)
            row['candidateHash'] = fingerprint(candidate)
            write(base / 'output/report.json', report)
            with self.assertRaisesRegex(ValueError, 'Invalid candidate'):
                bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')

    def test_cli_generation_failure_invalidates_previous_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'inputs').mkdir()
            (base / 'inputs/lexicon.json').write_text('malformed')
            (base / 'bundle').mkdir()
            (base / 'bundle/previous.json').write_text('{}')
            result = subprocess.run([sys.executable, '-m', 'tooling.production',
                                     str(base / 'inputs'), str(base / 'output'),
                                     '--bundle', str(base / 'bundle')],
                                    cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(0, result.returncode)
            self.assertFalse((base / 'bundle').exists())

    def test_packaging_cannot_replace_canonical_inputs_or_runner_output(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            (base / 'output/entries').mkdir(parents=True)
            marker = base / 'output/entries/retained.json'
            marker.write_text('{}')
            saved = (base / 'inputs/lexicon.json').read_bytes()
            with self.assertRaisesRegex(ValueError, 'overlaps canonical inputs'):
                bundle(base / 'output', ROOT / 'corpus', inputs=base / 'inputs',
                       inventory_path=base / 'inventory.json')
            for destination in (base / 'inputs', base / 'inputs/review-evidence',
                                base / 'output', base / 'output/entries'):
                with self.assertRaisesRegex(ValueError, 'overlaps canonical inputs'):
                    bundle(base / 'output', destination, inputs=base / 'inputs')
                self.assertEqual(saved, (base / 'inputs/lexicon.json').read_bytes())
                self.assertTrue(marker.exists())

    def test_bundle_replaces_obsolete_assets_and_rejects_stale_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            run(base / 'inputs', base / 'output')
            bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            before = {p.name: p.read_bytes() for p in (base / 'bundle').iterdir()}
            (base / 'bundle/obsolete.json').write_text('{}')
            bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            self.assertEqual(before, {p.name: p.read_bytes() for p in (base / 'bundle').iterdir()})
            report = read(base / 'output/report.json')
            report['inventoryHash'] = 'stale'
            write(base / 'output/report.json', report)
            with self.assertRaisesRegex(ValueError, 'inventory changed'):
                bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            self.assertFalse((base / 'bundle').exists())

    def test_bundle_rejects_changed_payload_inputs_and_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            report = run(base / 'inputs', base / 'output')
            row = next(r for r in report['entries'] if r['usable'])
            candidate_path = base / 'output/entries' / (row['id'].replace(':', '-') + '.json')
            saved = candidate_path.read_bytes()
            candidate_path.write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Changed candidate'):
                bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            candidate_path.write_bytes(saved)
            rules_path = base / 'inputs/rules.json'
            rules = read(rules_path)
            rules['changed'] = True
            write(rules_path, rules)
            with self.assertRaisesRegex(ValueError, 'compact inputs changed'):
                bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            del rules['changed']
            write(rules_path, rules)
            for path in (base / 'inputs/review-evidence').glob('*.json'):
                path.unlink()
            with self.assertRaisesRegex(ValueError, 'independent review changed'):
                bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')

    def test_preparation_from_clean_inputs_repairs_assets_and_invalidates_removed_reviews(self):
        from tooling.production.prepare import prepare
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'corpus').mkdir()
            self.production_inputs(base / 'corpus/production')
            for name in ('inventory.json', 'requirements.json'):
                shutil.copyfile(ROOT / 'corpus' / name, base / 'corpus' / name)
            destination = base / 'src/linguistic/production'
            with patch('tooling.production.prepare.ROOT', base):
                prepare()
                saved = {p.name: p.read_bytes() for p in destination.iterdir()}
                prepare()
                self.assertEqual(saved, {p.name: p.read_bytes() for p in destination.iterdir()})
                (destination / 'catalogue.json').write_text('broken')
                prepare()
                self.assertEqual(saved, {p.name: p.read_bytes() for p in destination.iterdir()})
                for path in (base / 'corpus/production/review-evidence').glob('*.json'):
                    path.unlink()
                with self.assertRaisesRegex(ValueError, 'No complete reviewed entries'):
                    prepare()
                self.assertFalse(destination.exists())

    def test_unassigned_source_gap_does_not_silently_receive_regular_forms(self):
        for supplied_map in (True, False):
            with self.subTest(supplied_map=supplied_map), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                record = self.inputs(base / 'inputs')
                if supplied_map:
                    shutil.copyfile(ROOT / 'corpus/production/matches.json', base / 'inputs/matches.json')
                record.update(entry_id='es:entry-06797', lemma='monitorear', base_lemma='monitorear')
                record.pop('provenance', None)
                write(base / 'inputs/lexicon.json', {'records': [record]})
                report = run(base / 'inputs', base / 'output')
                row = next(r for r in report['entries'] if r['id'] == 'es:entry-06797')
                self.assertEqual('source-assignment-missing', row['status'])
                self.assertFalse(row['usable'])
                self.assertEqual(0, row['renderedCells'])
                self.assertFalse((base / 'output/entries/es-entry-06797.json').exists())

    def test_unmatched_assignments_produce_complete_candidates_but_require_independent_review(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            # Keep shared approvals; remove the new lexical reviews only.
            identities = {'es:entry-06797', 'es:entry-09922', 'es:entry-08871'}
            for path in (base / 'inputs/review-evidence').glob('*.json'):
                evidence = read(path)
                evidence['decisions'] = [d for d in evidence['decisions']
                                         if d.get('unit') not in {'lexical:' + i for i in identities}]
                write(path, evidence)
            report = run(base / 'inputs', base / 'output')
            records = {r['entry_id']: r for r in read(base / 'inputs/lexicon.json')['records']}
            for identity in identities:
                row = next(r for r in report['entries'] if r['id'] == identity)
                self.assertEqual('review-required', row['status'])
                self.assertEqual(279, row['renderedCells'])
                self.assertEqual([], row['mechanicalErrors'])
                self.assertTrue(row['englishComplete'])
                self.assertFalse(row['usable'])
                self.assertIn('lexical:' + identity, row['review']['missing'])
                self.assertIn(records[identity]['provenance']['kind'], ('inferred', 'source_attested'))
            self.assertGreaterEqual(report['usableEntries'], 10)

    def test_resume_retains_atomic_entries_and_reevaluates_changed_reviews(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            real_replace = os.replace
            completed = []

            def interrupt_after_first_state(source, destination):
                real_replace(source, destination)
                if Path(destination).parent.name == 'states':
                    completed.append(Path(destination))
                    raise KeyboardInterrupt('synthetic interruption')

            with patch('os.replace', side_effect=interrupt_after_first_state):
                with self.assertRaises(KeyboardInterrupt):
                    run(base / 'inputs', base / 'output')
            self.assertEqual(1, len(completed))
            state = read(completed[0])
            candidate = base / 'output/entries' / completed[0].name
            saved = candidate.read_bytes(), candidate.stat().st_mtime_ns
            write(base / 'inputs/review-evidence/new-dispute.json', {
                'reviewer': {'kind': 'account-subagent', 'model': 'synthetic-test', 'effort': 'synthetic'},
                'decisions': [{'unit': 'lexical:' + state['id'],
                               'inputHash': state['inputs']['lexical:' + state['id']],
                               'verdict': 'dispute', 'reason': 'Synthetic unchanged disagreement',
                               'evidence': ['synthetic fixture']}]})
            report = run(base / 'inputs', base / 'output')
            row = next(row for row in report['entries'] if row['id'] == state['id'])
            self.assertEqual('review-required', row['status'])
            self.assertEqual(saved, (candidate.read_bytes(), candidate.stat().st_mtime_ns))
            self.assertEqual(report, run(base / 'inputs', base / 'output'))
            self.assertGreater(report['usableEntries'], 0)

    def test_resume_after_committed_candidate_or_state_directory_sync_failure(self):
        for scope in ('entries', 'states'):
            with self.subTest(scope=scope), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                record = self.inputs(base / 'inputs')
                baseline = run(base / 'inputs', base / 'output')
                name = record['entry_id'].replace(':', '-') + '.json'
                destination = base / 'output' / scope / name
                if scope == 'entries':
                    destination.write_text('{corrupt candidate')
                real_replace, real_fsync = os.replace, os.fsync
                committed = None
                failed_syncs = []

                def observe_commit(source, target):
                    nonlocal committed
                    real_replace(source, target)
                    committed = Path(target)

                def fail_directory_sync(descriptor):
                    if committed == destination and stat.S_ISDIR(os.fstat(descriptor).st_mode):
                        failed_syncs.append(str(committed))
                        raise OSError('synthetic directory sync failure after commit')
                    return real_fsync(descriptor)

                with patch('os.replace', side_effect=observe_commit), patch('os.fsync', side_effect=fail_directory_sync):
                    failed = run(base / 'inputs', base / 'output')
                self.assertEqual(3, len(failed_syncs))
                row = next(row for row in failed['entries'] if row['id'] == record['entry_id'])
                self.assertEqual('technical-error', row['status'])
                self.assertIn(str(destination), row['technicalFailure']['scope'])
                self.assertIn('exhausted 3 attempts', row['technicalFailure']['scope'])
                self.assertEqual(baseline, run(base / 'inputs', base / 'output'))

    def test_corrupt_checkpoint_and_exhausted_local_write_leave_other_entries_usable(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            baseline = run(base / 'inputs', base / 'output')
            usable = [row for row in baseline['entries'] if row['usable']]
            affected, unaffected = usable[:2]
            affected_path = base / 'output/entries' / (affected['id'].replace(':', '-') + '.json')
            unaffected_path = base / 'output/entries' / (unaffected['id'].replace(':', '-') + '.json')
            saved = unaffected_path.read_bytes(), unaffected_path.stat().st_mtime_ns
            affected_path.write_text('{corrupt')
            real_replace = os.replace
            attempts = []

            def fail_one_entry(source, destination):
                if Path(destination) == affected_path:
                    attempts.append(str(destination))
                    raise OSError('synthetic disk failure')
                return real_replace(source, destination)

            with patch('os.replace', side_effect=fail_one_entry):
                failed = run(base / 'inputs', base / 'output')
            self.assertEqual(3, len(attempts))
            row = next(row for row in failed['entries'] if row['id'] == affected['id'])
            self.assertEqual('technical-error', row['status'])
            self.assertFalse(row['usable'])
            self.assertIn(str(affected_path), row['technicalFailure']['scope'])
            self.assertIn('exhausted 3 attempts', row['technicalFailure']['scope'])
            self.assertEqual(baseline['usableEntries'] - 1, failed['usableEntries'])
            catalogue = bundle(base / 'output', base / 'bundle', inputs=base / 'inputs')
            self.assertIn(unaffected['id'], [entry['id'] for entry in catalogue])
            self.assertNotIn(affected['id'], [entry['id'] for entry in catalogue])
            self.assertEqual(saved, (unaffected_path.read_bytes(), unaffected_path.stat().st_mtime_ns))
            recovered = run(base / 'inputs', base / 'output')
            self.assertEqual(baseline, recovered)
            state_path = base / 'output/states' / unaffected_path.name
            state_path.write_text('[]')
            self.assertEqual(baseline, run(base / 'inputs', base / 'output'))

    def test_lexical_correction_rebuilds_only_affected_candidate_and_malformed_reviews_are_not_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            baseline = run(base / 'inputs', base / 'output')
            hablar = next(row for row in baseline['entries'] if row['lemma'] == 'hablar')
            unaffected = next(row for row in baseline['entries'] if row['lemma'] == 'comer')
            stable_path = base / 'output/entries' / (unaffected['id'].replace(':', '-') + '.json')
            saved = stable_path.read_bytes(), stable_path.stat().st_mtime_ns
            lexicon = read(base / 'inputs/lexicon.json')
            record = next(record for record in lexicon['records'] if record['lemma'] == 'hablar')
            record['english']['base'] = 'converse'
            write(base / 'inputs/lexicon.json', lexicon)
            changed = run(base / 'inputs', base / 'output')
            row = next(row for row in changed['entries'] if row['id'] == hablar['id'])
            self.assertEqual('review-required', row['status'])
            self.assertTrue(row['review']['stale'])
            self.assertEqual(baseline['usableEntries'] - 1, changed['usableEntries'])
            self.assertEqual('usable', next(row for row in changed['entries'] if row['id'] == unaffected['id'])['status'])
            candidate = read(base / 'output/entries' / (hablar['id'].replace(':', '-') + '.json'))
            self.assertEqual(['I converse'], candidate['contents'][0]['cells'][hablar['id'] + '-cell-001']['glosses'])
            self.assertEqual(saved, (stable_path.read_bytes(), stable_path.stat().st_mtime_ns))
            write(base / 'inputs/review-evidence/malformed.json', [])
            malformed = run(base / 'inputs', base / 'output')
            self.assertEqual(0, malformed['usableEntries'])
            row = next(row for row in malformed['entries'] if row['id'] == unaffected['id'])
            self.assertEqual('malformed.json', row['review']['invalid'][0]['artifact'])
            self.assertEqual(saved, (stable_path.read_bytes(), stable_path.stat().st_mtime_ns))

    def test_saved_batch_accounts_for_full_inventory_without_claiming_missing_review(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            record = self.inputs(base / 'inputs')
            report = run(base / 'inputs', base / 'output')
            self.assertEqual(10291, report['expectedEntries'])
            self.assertEqual(2871189, report['expectedCells'])
            self.assertEqual(10291, len(report['entries']))
            row = next(r for r in report['entries'] if r['id'] == record['entry_id'])
            self.assertEqual(279, row['renderedCells'])
            self.assertEqual([], row['mechanicalErrors'])
            self.assertEqual('review-required', row['status'])
            self.assertEqual(0, report['usableEntries'])
            self.assertEqual(10290, report['missingLexicalInputs'])
            candidate = read(base / 'output/entries' / (record['entry_id'].replace(':', '-') + '.json'))
            cell = next(c for c in candidate['detail']['cells'] if c['categoryId'] == 'es:present' and c.get('subjectId') == 'es:vos')
            self.assertEqual(['hablás'], cell['realization']['alternatives'])
            self.assertEqual(['you (Rioplatense voseo) speak'], candidate['contents'][0]['cells'][cell['id']]['glosses'])
            again = run(base / 'inputs', base / 'output')
            self.assertEqual(report, again)
            run(base / 'inputs', base / 'rebuilt')
            for artifact in (base / 'output').rglob('*.json'):
                self.assertEqual(artifact.read_bytes(), (base / 'rebuilt' / artifact.relative_to(base / 'output')).read_bytes())

    def test_changed_shared_input_invalidates_reviews_and_bad_entry_does_not_block_others(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            record = self.inputs(base / 'inputs')
            units = input_units(record, read(base / 'inputs/rules.json'), read(base / 'inputs/templates.json'), read(ROOT / 'corpus/requirements.json'))
            write(base / 'inputs/review-evidence/synthetic.json', {
                'reviewer': {'kind': 'account-subagent', 'model': 'synthetic-test', 'effort': 'synthetic'},
                'decisions': [{'unit': unit, 'inputHash': digest, 'verdict': 'pass', 'reason': 'Synthetic test decision only', 'evidence': ['synthetic fixture']}
                              for unit, digest in units.items()]})
            before = run(base / 'inputs', base / 'output')
            self.assertEqual(1, before['usableEntries'])
            rules = read(base / 'inputs/rules.json')
            rules['regular']['regular-ar']['present'][0] = 'BAD'
            write(base / 'inputs/rules.json', rules)
            broken = {'entry_id': 'es:entry-09734', 'lemma': 'wrong identity'}
            write(base / 'inputs/lexicon.json', {'records': [broken, record]})
            after = run(base / 'inputs', base / 'output')
            self.assertEqual(0, after['usableEntries'])
            row = next(r for r in after['entries'] if r['id'] == record['entry_id'])
            self.assertEqual('review-required', row['status'])
            self.assertTrue(row['review']['stale'])
            candidate = read(base / 'output/entries' / (record['entry_id'].replace(':', '-') + '.json'))
            cell = next(c for c in candidate['detail']['cells'] if c['categoryId'] == 'es:present' and c.get('subjectId') == 'es:yo')
            self.assertEqual(['hablBAD'], cell['realization']['alternatives'])
            self.assertEqual('input-error', next(r for r in after['entries'] if r['id'] == broken['entry_id'])['status'])

    def test_production_hortative_scope_cannot_be_accepted_without_required_lexical_gloss(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            inputs = base / 'inputs'
            self.production_inputs(inputs)
            before = run(inputs, base / 'output')
            baseline = before['usableEntries']
            self.assertGreaterEqual(baseline, 5)
            lexicon = read(inputs / 'lexicon.json')
            record = next(r for r in lexicon['records'] if r['lemma'] == 'hablar')
            del record['gloss_overrides']['es:use-252']
            write(inputs / 'lexicon.json', lexicon)
            after = run(inputs, base / 'output')
            self.assertEqual(baseline - 1, after['usableEntries'])
            row = next(r for r in after['entries'] if r['id'] == record['entry_id'])
            self.assertEqual('incomplete', row['status'])
            self.assertIn('es:use-252: required scoped English gloss missing', row['lexicalUnresolved'])

    def test_pronominal_clitics_accents_and_alternatives_survive_the_saved_runner(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.inputs(base / 'inputs')
            record = {
                'entry_id': 'es:entry-00879', 'lemma': 'arrepentirse', 'base_lemma': 'arrepentir',
                'pronominal': True, 'paradigm': 'regular-ir',
                'english': dict(zip(('base', 'third', 'past', 'participle', 'gerund'),
                                    ('repent', 'repents', 'repented', 'repented', 'repenting'))),
                'principal_parts': {'gerund': 'arrepintiendo', 'participle': 'arrepentido'},
                'forms': {
                    'affirmative-command': {'tu': ['arrepiente'], 'vos': ['arrepentí'],
                                            'nosotros': ['arrepintamos'], 'vosotros': ['arrepentid']},
                    'present-subjunctive': {'tu': ['arrepientas']},
                    'imperfect-subjunctive': {'yo': ['arrepintiera', 'arrepintiese']},
                },
                'impersonal': {'kind': 'absence', 'explanation': 'Synthetic personal-use decision.'},
            }
            write(base / 'inputs/lexicon.json', {'records': [record]})
            report = run(base / 'inputs', base / 'output')
            row = next(r for r in report['entries'] if r['id'] == record['entry_id'])
            self.assertEqual(279, row['renderedCells'])
            self.assertEqual([], row['mechanicalErrors'])
            candidate = read(base / 'output/entries/es-entry-00879.json')
            cells = candidate['detail']['cells']
            for category, subject, expected in [
                ('infinitive', None, ['arrepentirse']),
                ('gerund', None, ['arrepintiéndose']),
                ('compound-infinitive', None, ['haberse arrepentido']),
                ('compound-gerund', None, ['habiéndose arrepentido']),
                ('affirmative-command', 'tu', ['arrepiéntete']),
                ('affirmative-command', 'vos', ['arrepentite']),
                ('affirmative-command', 'nosotros', ['arrepintámonos']),
                ('affirmative-command', 'vosotros', ['arrepentíos']),
                ('negative-command', 'tu', ['no te arrepientas']),
                ('imperfect-subjunctive', 'yo', ['me arrepintiera', 'me arrepintiese']),
            ]:
                cell = next(c for c in cells if c['categoryId'] == 'es:' + category and
                            c.get('subjectId') == ('es:' + subject if subject else None))
                self.assertEqual(expected, cell['realization']['alternatives'])
            self.assertEqual(report, run(base / 'inputs', base / 'output'))

    def test_weather_and_personal_figurative_meanings_keep_their_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.inputs(base / 'inputs')
            record = {
                'entry_id': 'es:entry-06457', 'lemma': 'llover', 'paradigm': 'regular-er',
                'english': dict(zip(('base', 'third', 'past', 'participle', 'gerund'),
                                    ('rain', 'rains', 'rained', 'rained', 'raining'))),
                'forms': {'present': {'yo': ['lluevo'], 'el': ['llueve'], 'ellos': ['llueven']}},
                'impersonal': {'kind': 'weather'},
                'personal_usage': {'kind': 'figurative', 'explanation':
                                   'Figurative: fall or arrive in abundance; personal subjects do not describe weather.'},
                'restrictions': {'es:use-241': {'kind': 'absence', 'explanation':
                                              'Synthetic restriction for this command only.'}},
            }
            write(base / 'inputs/lexicon.json', {'records': [record]})
            report = run(base / 'inputs', base / 'output')
            row = next(r for r in report['entries'] if r['id'] == record['entry_id'])
            self.assertEqual(279, row['renderedCells'])
            self.assertEqual([], row['mechanicalErrors'])
            candidate = read(base / 'output/entries/es-entry-06457.json')
            cells = candidate['detail']['cells']
            meanings = candidate['contents'][0]['cells']
            personal = next(c for c in cells if c['useId'] == 'es:use-001')
            self.assertEqual(['lluevo'], personal['realization']['alternatives'])
            self.assertEqual(['I rain (Figurative: fall or arrive in abundance; personal subjects do not describe weather.)'],
                             meanings[personal['id']]['glosses'])
            weather = next(c for c in cells if c['categoryId'] == 'es:present' and 'subjectId' not in c)
            self.assertEqual(['llueve'], weather['realization']['alternatives'])
            self.assertEqual(['it rains'], meanings[weather['id']]['glosses'])
            command = next(c for c in cells if c['useId'] == 'es:use-241')
            self.assertEqual({'kind': 'absence'}, command['realization'])
            self.assertEqual('Synthetic restriction for this command only.', meanings[command['id']]['absenceExplanation'])
            self.assertEqual(report, run(base / 'inputs', base / 'output'))

    def test_malformed_lexical_record_does_not_discard_valid_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            lexicon = read(base / 'inputs/lexicon.json')
            baseline = run(base / 'inputs', base / 'output')['usableEntries']
            lexicon['records'].append({'lemma': 'malformed identity'})
            write(base / 'inputs/lexicon.json', lexicon)
            report = run(base / 'inputs', base / 'output')
            self.assertEqual(baseline, report['usableEntries'])
            self.assertEqual(1, len(report['inputExceptions']))
            self.assertEqual(10291, len(report['entries']))

    def test_malformed_lexical_review_isolated_to_its_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            self.production_inputs(base / 'inputs')
            baseline = run(base / 'inputs', base / 'output')['usableEntries']
            write(base / 'inputs/review-evidence/bad-comer.json', {
                'reviewer': {'kind': 'account-subagent', 'model': 'synthetic-test', 'effort': 'synthetic'},
                'decisions': [{'unit': 'lexical:es:entry-02253', 'verdict': 'pass'}]})
            report = run(base / 'inputs', base / 'output')
            self.assertEqual(baseline - 1, report['usableEntries'])
            self.assertEqual('review-required', next(r for r in report['entries'] if r['lemma'] == 'comer')['status'])
            self.assertEqual('usable', next(r for r in report['entries'] if r['lemma'] == 'tener')['status'])


if __name__ == '__main__':
    unittest.main()
