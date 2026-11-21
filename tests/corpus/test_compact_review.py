"""Paid independent review at the production approval boundary."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.corpus.common import fingerprint, read, write
from tooling.production import compact_review as review
from tooling.production.runner import reviews_for, input_units, expand_production_entry


class CompactReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.dest = self.base/'inputs/highest-frequency'
        self.dest.mkdir(parents=True)
        self.patch = patch.object(review.paid, 'DEST', self.dest)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.name = 'independent-test'
        root = Path(__file__).resolve().parents[2]
        self.record = next(r for r in read(root/'corpus/production/lexicon.json')['records'] if r['lemma']=='hablar')
        self.context = {k:read(root/'corpus/production'/(k+'.json')) for k in ('rules','templates')}
        self.context['requirements'] = read(root/'corpus/requirements.json')
        archive = next(s['archive'] for s in read(root/'corpus/production/sources.json')['sources'] if s['id']=='kaikki-Spanish-local')
        entry = {'word':'hablar','pos':'verb','senses':[{'glosses':['to speak']}],'head_templates':[]}
        write(self.dest.parent/'sources.json',read(root/'corpus/production/sources.json'))
        self.evidence = {'archive':archive,'entries':{'hablar':[{'jsonlLine':1,
            'lineSha256':fingerprint(entry),'sourceEntry':entry}]}}
        self.source_hash = fingerprint(self.evidence)
        source_patch = patch.object(review.paid,'_pinned_dictionary',return_value=json.loads(json.dumps(self.evidence)))
        source_patch.start(); self.addCleanup(source_patch.stop)
        self.configure('es:entry-00001')

    def configure(self, identity):
        self.record['entry_id'] = identity
        self.unit = 'lexical:'+identity
        units = input_units(self.record,self.context['rules'],self.context['templates'],self.context['requirements'])
        self.digest = units[self.unit]
        result = expand_production_entry(self.record,self.context['requirements'],self.context['rules'],self.context['templates'])
        self.payload = [review.review_material(self.record,self.evidence,result,units,self.context['requirements'])]
        self.answer = {'records':[{'entry_id':identity,'inputHash':self.digest,
                        'verdict':'pass','reason':'Selected sense and diagnostic forms agree.',
                        'evidence':['Supplied dictionary sense and command diagnostics.']}]}
        self.job = {'purpose':'independent-compact-review','ticket':'app-5u1.2.2.5',
                    'endpoint':review.paid.ENDPOINT,'body':{
            'model':review.paid.MODEL,'reasoning_effort':'low','messages':[
                {'role':'system','content':review.PROMPT},
                {'role':'user','content':json.dumps(self.payload)}]},'evidenceHash':fingerprint(self.evidence),
            'reviewBindings':{'records':[self.record],'context':self.context,'units':{identity:units}}}
        self.save()

    def save(self):
        response = {'model':review.paid.MODEL,'choices':[
            {'finish_reason':'stop','message':{'content':json.dumps(self.answer)}}]}
        write(self.dest/(self.name+'-job.json'),self.job)
        write(self.dest/'paid-usage.json',{'calls':[{'name':self.name,'requestHash':fingerprint(self.job),
                                                  'responseHash':fingerprint(response),'verifiedSourceHash':self.source_hash,
                                                  'sourceArchiveHash':self.evidence['archive']['sha256']}]})
        write(self.dest/(self.name+'-evidence.json'),self.evidence)
        write(self.dest/(self.name+'-decisions.json'),self.answer)
        write(self.dest/(self.name+'-response.json'),response)

    def gate(self, artifact):
        folder = self.base/'inputs/review-evidence'
        folder.mkdir(parents=True,exist_ok=True)
        write(folder/'paid.json',artifact)
        return reviews_for(folder.parent,{self.unit:self.digest})

    def test_current_bound_paid_review_passes_existing_gate(self):
        self.assertTrue(self.gate(review.review_artifact(self.name))['passed'])

    def test_generation_response_cannot_be_promoted_to_review(self):
        self.job['purpose'] = 'generation'; self.save()
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_changed_paid_request_is_rejected(self):
        self.save()
        self.job['body']['messages'][1]['content'] += ' '
        write(self.dest/(self.name+'-job.json'),self.job)
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_sampled_pass_waits_for_targeted_review(self):
        self.configure('es:entry-00020')
        artifact = review.review_artifact(self.name)
        self.assertFalse(self.gate(artifact)['passed'])
        self.assertEqual([],artifact['decisions'])
        self.assertEqual(1,len(artifact['pending']))

    def test_fabricated_or_changed_artifact_does_not_pass(self):
        artifact = review.review_artifact(self.name)
        artifact['decisions'][0]['reason'] = 'Invented approval'
        self.assertFalse(self.gate(artifact)['passed'])

    def test_duplicate_or_unbound_verdict_is_rejected(self):
        for change in ('duplicate','hash'):
            with self.subTest(change=change):
                original = json.loads(json.dumps(self.answer))
                if change == 'duplicate': self.answer['records'] *= 2
                else: self.answer['records'][0]['inputHash'] = 'b'*64
                self.save()
                with self.assertRaises(ValueError): review.review_artifact(self.name)
                self.answer = original

    def test_paid_request_cannot_misrepresent_record_or_sample_hold(self):
        for defect in ('record','sample'):
            with self.subTest(defect=defect):
                self.configure('es:entry-00020')
                if defect == 'record': self.payload[0]['record']['english'] = {'base':'fabricated'}
                else: self.payload[0]['targetedReviewRequired'] = False
                self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
                self.save()
                with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_response_and_decisions_cannot_both_be_replaced(self):
        self.answer['records'][0]['reason'] = 'Fabricated approval'
        write(self.dest/(self.name+'-decisions.json'),self.answer)
        write(self.dest/(self.name+'-response.json'),{'model':review.paid.MODEL,'choices':[
            {'finish_reason':'stop','message':{'content':json.dumps(self.answer)}}]})
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_extra_unit_cannot_disable_current_diagnostic_check(self):
        self.job['reviewBindings']['units'][self.record['entry_id']]['irrelevant'] = 'extra'
        self.payload[0]['diagnostics'][0]['english'] = {'glosses':['fabricated']}
        self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
        self.save()
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_paid_request_cannot_fabricate_dictionary_evidence(self):
        self.evidence['entries']['hablar'][0]['sourceEntry']['senses'][0]['glosses'] = ['fabricated']
        self.job['evidenceHash'] = fingerprint(self.evidence)
        self.payload[0]['dictionary'][0]['senses'][0]['glosses'] = ['fabricated']
        self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
        self.save()
        with self.assertRaises(ValueError): review.paid.verify_dictionary_evidence(self.evidence)
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_empty_dictionary_evidence_is_not_approval_evidence(self):
        self.evidence['entries']['hablar'] = []
        self.job['evidenceHash'] = fingerprint(self.evidence)
        self.payload[0]['dictionary'] = []
        self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
        self.save()
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_offline_approval_does_not_need_original_archive(self):
        with patch.object(review.paid,'_pinned_dictionary',side_effect=FileNotFoundError('offline')):
            self.assertTrue(self.gate(review.review_artifact(self.name))['passed'])

    def test_new_contract_reduces_routine_diagnostics_and_preserves_old_reviews(self):
        self.record['gloss_overrides'] = {}
        self.configure('es:entry-00001')
        old = self.payload[0]['diagnostics']
        self.job['reviewVersion'] = 2
        self.job['body']['messages'][0]['content'] = review.PROMPT_V2
        self.payload[0] = review.review_material(self.record,self.evidence,
            expand_production_entry(self.record,self.context['requirements'],self.context['rules'],self.context['templates']),
            self.job['reviewBindings']['units'][self.record['entry_id']],self.context['requirements'],version=2)
        self.assertLess(len(self.payload[0]['diagnostics']),len(old))
        self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
        self.save()
        self.assertTrue(self.gate(review.review_artifact(self.name))['passed'])
        self.configure('es:entry-00001')
        self.assertTrue(self.gate(review.review_artifact(self.name))['passed'])

    def test_source_examples_and_topic_labels_reach_new_review_contract(self):
        self.record['senses'] = [{'id':'selected','meaning':'to speak'}]
        source = self.evidence['entries']['hablar'][0]['sourceEntry']
        source['senses'] = [
            {'id':'selected','glosses':['to speak'], 'raw_glosses':['(formal) to speak'],
             'topics':['linguistics'], 'examples':[{'text':'hablar claro','english':'speak clearly',
                                                    'bold_text_offsets':[[0,6]]}]},
            {'id':'other','glosses':['another sense'], 'examples':[{'text':'unselected example'}]}]
        self.source_hash = fingerprint(self.evidence)
        self.configure('es:entry-00001')
        result = expand_production_entry(self.record,self.context['requirements'],self.context['rules'],self.context['templates'])
        units = self.job['reviewBindings']['units'][self.record['entry_id']]
        old = review.review_material(self.record,self.evidence,result,units,self.context['requirements'],version=2)
        new = review.review_material(self.record,self.evidence,result,units,self.context['requirements'],version=3)
        self.assertNotIn('examples',old['dictionary'][0]['senses'][0])
        sense = new['dictionary'][0]['senses'][0]
        self.assertEqual(['(formal) to speak'],sense['raw_glosses'])
        self.assertEqual(['linguistics'],sense['topics'])
        self.assertEqual([{'text':'hablar claro','english':'speak clearly'}],sense['examples'])
        self.assertNotIn('examples',new['dictionary'][0]['senses'][1])
        self.assertEqual(old['diagnostics'],new['diagnostics'])
        self.job['reviewVersion'] = 3
        self.job['body']['messages'][0]['content'] = review.PROMPT_V3
        self.job['body']['messages'][1]['content'] = json.dumps([new])
        self.save()
        self.assertTrue(self.gate(review.review_artifact(self.name))['passed'])
        new['dictionary'][0]['senses'][0]['examples'][0]['english'] = 'invented support'
        self.job['body']['messages'][1]['content'] = json.dumps([new])
        self.save()
        with self.assertRaises(ValueError): review.review_artifact(self.name)

    def test_real_imported_routine_records_receive_small_review_batches(self):
        root = Path(__file__).resolve().parents[2]
        records = [r for r in read(root/'corpus/production/lexicon.json')['records']
                   if r['lemma'] in ('redactar','datar')]
        self.assertEqual(2,len(records))
        self.assertEqual([2],[len(group) for group in review.review_groups(records)])
        for record in records:
            result = expand_production_entry(record,self.context['requirements'],self.context['rules'],self.context['templates'])
            units = input_units(record,self.context['rules'],self.context['templates'],self.context['requirements'])
            evidence = {'entries':{record['lemma']:[{'sourceEntry':{'senses':[]}}]}}
            material = review.review_material(record,evidence,result,units,self.context['requirements'],version=2)
            self.assertEqual(8,len(material['diagnostics']))
            commands = {(d['category'],d['subject']) for d in material['diagnostics']}
            self.assertIn(('es:affirmative-command','es:vos'),commands)
            self.assertIn(('es:negative-command','es:tu'),commands)

    def test_stem_changing_source_forms_retain_broad_diagnostics(self):
        root = Path(__file__).resolve().parents[2]
        record = next(r for r in read(root/'corpus/production/lexicon.json')['records'] if r['lemma']=='pensar')
        self.assertTrue(review.broad_diagnostics(record))

    def test_output_budget_keeps_complex_reviews_singleton(self):
        routine = {**self.record,'gloss_overrides':{}}
        restricted = {**routine,'usage_restrictions':['Subjectless weather only']}
        records = [routine,routine,restricted,routine]
        groups = list(review.review_groups(records))
        self.assertEqual([2,1,1],[len(group) for group in groups])
        self.assertEqual(records,[record for group in groups for record in group])

    def test_restricted_records_keep_broad_diagnostics(self):
        self.record['usage_restrictions'] = ['Subjectless weather only']
        result = expand_production_entry(self.record,self.context['requirements'],self.context['rules'],self.context['templates'])
        units = self.job['reviewBindings']['units'][self.record['entry_id']]
        old = review.review_material(self.record,self.evidence,result,units,self.context['requirements'])
        new = review.review_material(self.record,self.evidence,result,units,self.context['requirements'],version=2)
        self.assertEqual(old['diagnostics'],new['diagnostics'])

    def test_preflight_rejects_bad_worker_metadata_before_rebuild(self):
        from tooling.production.runner import preflight_review
        artifact = review.review_artifact(self.name)
        self.assertEqual(artifact,preflight_review(artifact,self.dest.parent))
        artifact = {'reviewer':{'kind':'account-subagent','model':'gpt-6.1-terra','effort':'low'},
                    'decisions':[{'unit':self.unit,'inputHash':self.digest,'verdict':'pass',
                                  'reason':'Source supports this sense.','evidence':['sense 1']}]}
        preflight_review(artifact,self.dest.parent)
        artifact['decisions'][0]['verdict'] = 'accept'
        with self.assertRaises(ValueError): preflight_review(artifact,self.dest.parent)
        artifact['decisions'][0]['verdict'] = 'pass'
        del artifact['reviewer']['effort']
        with self.assertRaises(KeyError): preflight_review(artifact,self.dest.parent)

    def test_sampling_uses_stable_identity(self):
        self.assertEqual(1,sum(review.sampled('es:entry-'+str(i).zfill(5)) for i in range(1,21)))


if __name__ == '__main__':
    unittest.main()
