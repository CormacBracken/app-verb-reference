"""Resumption must reuse saved decisions and preserve paid-call boundaries."""
import importlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import ExitStack, redirect_stdout

from tooling.corpus.common import write, read

routine = importlib.import_module('corpus.production.highest-frequency.continuation')
pending = importlib.import_module('corpus.production.highest-frequency.pending_continuation')


class ContinuationTests(unittest.TestCase):
    def test_saved_pass_and_pending_are_not_sent_for_paid_review_twice(self):
        for verdict in ('pass','pending'):
            with self.subTest(verdict=verdict), tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
                dest=Path(directory)/'highest-frequency';dest.mkdir();inputs=dest.parent
                (inputs/'review-evidence').mkdir()
                identity='es:entry-00001';unit='lexical:'+identity;digest='a'*64
                record={'entry_id':identity,'lemma':'hablar'}
                write(dest/'batch-test-records.json',{'records':[record],'inputUnits':{'hablar':{unit:digest}}})
                artifact={'reviewer':{'kind':'account-subagent','model':'gpt-6.1-terra','effort':'low'},'decisions':[],'pending':[]}
                if verdict=='pass':artifact['decisions']=[{'unit':unit,'inputHash':digest,'verdict':'pass','reason':'Supported sense and forms.','evidence':['Source sense.']}]
                else:artifact['pending']=[{'entry_id':identity,'reason':'Targeted review required.'}]
                def prepare(batch,name,ids):write(dest/(name+'-job.json'),{'maxCostUSD':0})
                stack.enter_context(patch.object(routine,'p',dest));stack.enter_context(patch.object(routine,'inputs',inputs));stack.enter_context(patch.object(routine,'events',dest/'events.jsonl'))
                stack.enter_context(patch.object(routine,'remaining',return_value=6))
                stack.enter_context(patch.object(routine.review,'prepare',side_effect=prepare))
                stack.enter_context(patch.object(routine.review,'review_groups',side_effect=lambda records, evidence=None:[records] if records else []))
                stack.enter_context(patch.object(routine.review,'review_artifact',return_value=artifact))
                dispatch=stack.enter_context(patch.object(routine,'command',return_value=True))
                judged={}
                with redirect_stdout(io.StringIO()):
                    routine.review_batch('batch-test',judged);routine.review_batch('batch-test',judged)
                self.assertEqual(1,dispatch.call_count)
                self.assertEqual({digest},judged[unit])

    def pending_fixture(self, directory, stack):
        root=Path(directory);dest=root/'corpus/production/highest-frequency';dest.mkdir(parents=True)
        upstream=root/'upstream.json';write(upstream,{'state':'succeeded'})
        write(dest/'continuation-status.json',{'kind':'routine-execution-ended'})
        write(dest/'pending-routine-selection.json',{'entries':[{'id':'es:entry-00001','lemma':'hablar'}]})
        write(dest/'paid-usage.json',{'calls':[]});write(dest.parent/'lexicon.json',{'records':[]})
        for name in ('rules','templates'):write(dest.parent/(name+'.json'),{})
        write(root/'corpus/requirements.json',{})
        stack.enter_context(patch.object(pending,'DEST',dest));stack.enter_context(patch.object(pending,'UPSTREAM',upstream));stack.enter_context(patch.object(pending.paid,'ROOT',root))
        stack.enter_context(patch.object(pending.paid,'dictionary_evidence',return_value={'entries':{'hablar':[{}]}}))
        return dest

    def test_missing_dictionary_is_held_without_dispatch(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack)
            stack.enter_context(patch.object(pending.paid,'dictionary_evidence',return_value={'entries':{}}))
            dispatch=stack.enter_context(patch.object(pending.paid,'dispatch'))
            with redirect_stdout(io.StringIO()):pending.main()
            dispatch.assert_not_called()
            self.assertEqual('hablar',read(dest/'pending-routine-missing-dictionary.json')['entries'][0]['lemma'])

    def test_saved_packet_does_not_reimport_old_generation(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack);name='pending-routine-001'
            (dest/(name+'.reserved')).write_text('.01')
            write(dest/(name+'-decisions.json'),{})
            write(dest/(name+'-terra-input.json'),{'entries':[]})
            write(dest.parent/'lexicon.json',{'records':[{'entry_id':'es:entry-00001'}]})
            integrate=stack.enter_context(patch.object(pending.importer,'integrate'))
            with redirect_stdout(io.StringIO()):pending.main()
            integrate.assert_not_called()

    def test_partial_records_without_packet_resume_import(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack);name='pending-routine-001'
            (dest/(name+'.reserved')).write_text('.01')
            write(dest/(name+'-decisions.json'),{})
            write(dest/(name+'-records.json'),{'records':[]})
            integrate=stack.enter_context(patch.object(pending.importer,'integrate',side_effect=RuntimeError('resume reached')))
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError,'resume reached'):
                pending.main()
            integrate.assert_called_once_with(name)

    def test_uncertain_reserved_call_stops_before_another_paid_call(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack);name='pending-routine-001'
            (dest/(name+'.reserved')).write_text('.01')
            write(dest/'paid-usage.json',{'calls':[{'name':name,'status':'reserved'}]})
            dispatch=stack.enter_context(patch.object(pending.paid,'dispatch'))
            with redirect_stdout(io.StringIO()):pending.main()
            dispatch.assert_not_called()
            self.assertEqual('uncertain-call-stop',read(dest/'pending-continuation-status.json')['kind'])

    def test_stale_prepared_job_is_not_dispatched(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack)
            write(dest/'pending-routine-001-job.json',{'body':{'messages':[{'content':pending.paid.PROMPT},{'content':json.dumps([{'entry_id':'another','lemma':'another'}])}]}})
            dispatch=stack.enter_context(patch.object(pending.paid,'dispatch'))
            with redirect_stdout(io.StringIO()):pending.main()
            dispatch.assert_not_called()
            self.assertEqual('stale-prepared-job-held',read(dest/'pending-continuation-status.json')['kind'])

    def test_interrupted_preparation_finishes_instructions_before_dispatch(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack)
            write(dest/'pending-routine-001-job.json',{'body':{'messages':[{'content':pending.paid.PROMPT},{'content':json.dumps([{'entry_id':'es:entry-00001','lemma':'hablar'}])}]}})
            def dispatch(name):
                job=read(dest/(name+'-job.json'))
                self.assertIn('tables are nonreflexive',job['body']['messages'][0]['content'])
                self.assertGreater(job['inputTokenBound'],4096)
                raise ValueError('Ticket cap exceeded')
            call=stack.enter_context(patch.object(pending.paid,'dispatch',side_effect=dispatch))
            with redirect_stdout(io.StringIO()):pending.main()
            self.assertEqual(1,call.call_count)

    def test_validation_failure_stops_without_preparing_more_jobs(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            dest=self.pending_fixture(directory,stack)
            job={'body':{'messages':[{'content':pending.paid.PROMPT},{'content':json.dumps([{'entry_id':'es:entry-00001','lemma':'hablar'}])}]}}
            write(dest/'pending-routine-001-job.json',job)
            prepare=stack.enter_context(patch.object(pending.paid,'prepare',return_value=job))
            dispatch=stack.enter_context(patch.object(pending.paid,'dispatch',side_effect=ValueError('Unexpected model/settings')))
            with redirect_stdout(io.StringIO()):pending.main()
            self.assertEqual(1,dispatch.call_count)
            prepare.assert_not_called()
            self.assertEqual('paid-call-held',read(dest/'pending-continuation-status.json')['kind'])
