"""Recovery workflow outcomes: local holds continue; technical failure stops."""
import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from tooling.corpus.common import read, write
from tooling.production import lexical_recovery as recovery
from tooling.production import enrichment_import


class LexicalRecoveryTests(unittest.TestCase):
    def test_source_triage_holds_missing_definitions_but_does_not_treat_unselected_aspect_as_defect(self):
        plan=read(recovery.paid.DEST/'lexical-recovery-plan.json')
        for lemma,held in [('avaluar',True),('confabular',True),('cabrear',False),('conmutar',False),('amanecer',True),('pastar',True),('petrificar',True),('compatibilizar',True)]:
            row=next(r for r in plan['entries'] if r['lemma']==lemma)
            evidence=read(recovery.paid.DEST/(row['originalBatch']+'-evidence.json'))['entries'][lemma]
            reason=recovery.routine_route(row,{'status':'exact-match'},evidence)
            self.assertEqual(held,reason is not None,lemma)

    def fixture(self, directory):
        root=Path(directory)
        batches=[{'name':name,'entries':[]} for name in ('first','second')]
        write(root/'plan.json',{'batches':batches})
        for batch in batches:
            write(root/(batch['name']+'-job.json'),{})
        return root

    def test_transport_failure_stops_before_unrelated_paid_call_and_resume_keeps_reservation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.fixture(directory)
            def fail(name):
                (root/(name+'.reserved')).write_text('.01')
                raise OSError('provider unavailable')
            with patch.object(recovery.paid,'DEST',root),patch.object(recovery,'PLAN',root/'plan.json'),patch.object(recovery.paid,'dispatch',side_effect=fail) as dispatch:
                self.assertEqual([],recovery.run(2))
                dispatch.assert_called_once_with('first')
                self.assertEqual('held',read(root/'first-status.json')['state'])
                self.assertFalse((root/'second-status.json').exists())
                dispatch.reset_mock()
                self.assertEqual([],recovery.run(2))
                dispatch.assert_not_called()
                self.assertFalse((root/'second-status.json').exists())

    def test_saved_reviewed_batch_is_reused_without_paid_or_import_work(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.fixture(directory)
            write(root/'first-status.json',{'state':'reviewed'})
            with patch.object(recovery.paid,'DEST',root),patch.object(recovery,'PLAN',root/'plan.json'),patch.object(recovery.paid,'dispatch') as dispatch,patch.object(recovery,'integrate') as integrate:
                self.assertEqual([],recovery.run(1))
                dispatch.assert_not_called();integrate.assert_not_called()

    def test_saved_incomplete_provider_answer_stops_run_without_retrying_or_dispatching_next(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.fixture(directory)
            write(root/'first-response.json',{'choices':[{'finish_reason':'length'}]})
            saved=(root/'first-response.json').read_bytes()
            with patch.object(recovery.paid,'DEST',root),patch.object(recovery,'PLAN',root/'plan.json'),patch.object(enrichment_import,'saved_batch',side_effect=ValueError('Incomplete provider answer')),patch.object(recovery.paid,'dispatch') as dispatch:
                self.assertEqual([],recovery.run(2))
                self.assertEqual('held',read(root/'first-status.json')['state'])
                self.assertFalse((root/'second-status.json').exists())
                self.assertEqual(saved,(root/'first-response.json').read_bytes())
                dispatch.assert_not_called()

    def test_supervisor_receives_failure_exit_for_held_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.fixture(directory)
            write(root/'first-status.json',{'state':'held','error':'provider unavailable'})
            with patch.object(recovery.paid,'DEST',root),patch.object(recovery,'PLAN',root/'plan.json'),patch.object(recovery,'run',return_value=[]),patch('sys.argv',['lexical-recovery','run']):
                with self.assertRaises(SystemExit) as caught:
                    recovery.main()
                self.assertEqual(1,caught.exception.code)

    def test_local_lexical_holds_do_not_block_next_saved_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            root=self.fixture(directory)
            for name in ('first','second'):
                write(root/(name+'-response.json'),{})
                write(root/(name+'-records.json'),{'records':[]})
                write(root/(name+'-escalations.json'),{'entries':[{'entry_id':'held'},{'entry_id':'held'}]})
            with patch.object(recovery.paid,'DEST',root),patch.object(recovery,'PLAN',root/'plan.json'),patch.object(recovery,'integrate') as integrate,patch.object(recovery,'remaining',return_value=1.0),patch.object(recovery.paid,'dispatch') as dispatch:
                results=recovery.run(2)
                self.assertEqual(['first','second'],[row['name'] for row in results])
                self.assertTrue(all(row['unresolved']==1 for row in results))
                self.assertEqual(2,integrate.call_count)
                dispatch.assert_not_called()

    def test_missing_generation_identity_is_visible_and_other_complete_entry_imports(self):
        original_root=recovery.paid.ROOT
        original_read=read
        decisions=read(recovery.paid.DEST/'representative-decisions.json')['records']
        generated=next(r for r in decisions if r['lemma']=='trabajar')
        evidence=read(recovery.paid.DEST/'representative-evidence.json')
        tables=read(recovery.paid.DEST/'representative-source-tables.json')
        job={'body':{'messages':[{}, {'content':json.dumps([
            {'entry_id':generated['entry_id'],'lemma':'trabajar'},
            {'entry_id':'es:entry-09018','lemma':'salir'}])}]}}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); dest=root/'corpus/production/highest-frequency'
            dest.mkdir(parents=True)
            definitions=root/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
            definitions.parent.mkdir(parents=True)
            definitions.write_bytes((original_root/definitions.relative_to(root)).read_bytes())
            def fixture_read(path):
                path=Path(path)
                if path.exists():
                    return original_read(path)
                value=original_read(original_root/path.relative_to(root))
                if path.name=='lexicon.json':
                    value['records']=[r for r in value['records'] if r['entry_id']!=generated['entry_id']]
                return value
            with patch.object(enrichment_import,'ROOT',root),patch.object(enrichment_import,'DEST',dest),patch.object(enrichment_import,'read',side_effect=fixture_read),patch.object(enrichment_import,'saved_batch',return_value=({'records':[generated]},evidence,job)),patch.object(enrichment_import.importer,'source_tables',return_value={'trabajar':tables['trabajar']}):
                enrichment_import.integrate('incomplete',allow_missing=True)
            imported=read(root/'corpus/production/lexicon.json')['records']
            self.assertEqual(1,sum(r['entry_id']==generated['entry_id'] for r in imported))
            held=read(dest/'incomplete-escalations.json')['entries']
            self.assertEqual(['es:entry-09018'],[r['entry_id'] for r in held])
            self.assertIn('omitted',held[0]['reason'])

    def test_unresolved_link_is_escalated_even_when_generation_claims_no_uncertainty(self):
        original_root = recovery.paid.ROOT
        generated = next(r for r in read(recovery.paid.DEST/'representative-decisions.json')['records'] if r['lemma']=='trabajar')
        generated['unresolved'] = []
        evidence = read(recovery.paid.DEST/'representative-evidence.json')
        evidence['links'] = {'trabajar':[{'headword':'missing','senseId':'s1','status':'missing'}]}
        job = {'body':{'messages':[{}, {'content':json.dumps([{'entry_id':generated['entry_id'],'lemma':'trabajar'}])}]}}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); dest=root/'corpus/production/highest-frequency'
            dest.mkdir(parents=True)
            definitions=root/'corpus/sources/conjugate-esp/upstream/src/data/definitions.json'
            definitions.parent.mkdir(parents=True)
            definitions.write_bytes((original_root/definitions.relative_to(root)).read_bytes())
            def fixture_read(path):
                path=Path(path)
                value=read(path if path.exists() else original_root/path.relative_to(root))
                if path.name=='lexicon.json':
                    value['records']=[r for r in value['records'] if r['entry_id']!=generated['entry_id']]
                return value
            with patch.object(enrichment_import,'ROOT',root),patch.object(enrichment_import,'DEST',dest),patch.object(enrichment_import,'read',side_effect=fixture_read),patch.object(enrichment_import,'saved_batch',return_value=({'records':[generated]},evidence,job)):
                enrichment_import.integrate('linked')
            held = read(dest/'linked-escalations.json')['entries']
            self.assertEqual('missing',held[0]['linkedEvidence'][0]['status'])
            self.assertEqual([],read(dest/'linked-records.json')['records'])


if __name__=='__main__':
    unittest.main()
