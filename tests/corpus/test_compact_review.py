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

    def prepare_current(self, records=None):
        records = records or [self.record]
        root = self.base/'repo'
        (root/'corpus/production').mkdir(parents=True, exist_ok=True)
        for name, value in self.context.items():
            write(root/('corpus/requirements.json' if name == 'requirements' else 'corpus/production/'+name+'.json'),value)
        write(root/'corpus/production/lexicon.json',{'records':records})
        write(root/'corpus/inventory.json',{'entries':[{'id':r['entry_id'],'lemma':r['lemma']} for r in records]})
        write(root/'corpus/production/sources.json',read(self.dest.parent/'sources.json'))
        write(self.dest/'generation-records.json',{'records':records})
        payload = [{'entry_id':r['entry_id'],'lemma':r['lemma'],'dictionary':[
            {'senses':x['sourceEntry'].get('senses',[]),'head_templates':x['sourceEntry'].get('head_templates',[])}
            for x in self.evidence['entries'][r['lemma']]]} for r in records]
        job = {'ticket':'app-5u1.2.2.5','body':{'messages':[{'role':'system','content':review.paid.PROMPT},
                {'role':'user','content':json.dumps(payload)}]},'evidenceHash':fingerprint(self.evidence)}
        response = {'model':review.paid.MODEL,'choices':[{'finish_reason':'stop','message':{'content':'{"records":[]}'}}]}
        write(self.dest/'generation-job.json',job)
        write(self.dest/'generation-evidence.json',self.evidence)
        write(self.dest/'generation-response.json',response)
        write(self.dest/'generation-decisions.json',{'records':[]})
        write(self.dest/'paid-usage.json',{'calls':[{'name':'generation','requestHash':fingerprint(job),'responseHash':fingerprint(response)}]})
        with patch.object(review.paid,'ROOT',root), patch.object(review.paid,'_pinned_dictionary',return_value=self.evidence):
            return review.prepare('generation','projected',[r['entry_id'] for r in records])

    def test_prepared_review_projects_selected_sense_and_reconstructs_exact_request(self):
        self.record['senses'] = [{'id':'selected','meaning':'to speak'}]
        source = self.evidence['entries']['hablar'][0]['sourceEntry']
        source['senses'] = [
            {'id':'selected','glosses':['to speak'],'raw_tags':['formal and regional'],
             'examples':[{'text':'hablar claro'}],'sense_link':'related'},
            {'id':'irrelevant','glosses':['obsolete unrelated meaning']},
            {'id':'related','glosses':['linked meaning'],'tags':['transitive']}]
        self.source_hash = fingerprint(self.evidence)
        job = self.prepare_current()
        loaded = review.paid.load_job(self.dest,'projected')
        payload = json.loads(loaded['body']['messages'][1]['content'])
        self.assertEqual(4,loaded['reviewVersion'])
        senses = payload['records'][0]['dictionary'][0]['senses']
        self.assertEqual(['selected','related'],[s['id'] for s in senses])
        self.assertEqual(['formal and regional'],senses[0]['raw_tags'])
        self.assertEqual([{'text':'hablar claro'}],senses[0]['examples'])
        self.assertEqual('related',senses[0]['sense_link'])
        self.assertNotIn('body',job)
        self.assertNotIn('reviewBindings',job)
        self.assertEqual(loaded['body'],json.loads(review.paid.request_bytes(self.dest,job)))
        self.assertEqual(self.evidence,review.paid.load_evidence(self.dest,job,'projected'))

    def settle_prepared(self, verdict='pass', name='projected'):
        job = read(self.dest/(name+'-job.json'))
        loaded = review.paid.load_job(self.dest,name)
        payload = json.loads(loaded['body']['messages'][1]['content'])['records']
        answer = {'records':[{'entry_id':p['entry_id'],'inputHash':p['inputHash'],
                    'verdict':verdict,'reason':'Selected source sense supports the English arguments.',
                    'evidence':[p['evidenceReferences'][0]]} for p in payload]}
        response = {'model':review.paid.MODEL,'choices':[{'finish_reason':'stop','message':{'content':json.dumps(answer)}}]}
        from tooling.production.evidence import EvidenceStore
        ref = EvidenceStore(self.dest.parent/'evidence-store').put_bytes(json.dumps(response,indent=2).encode())
        write(self.dest/(name+'-decisions.json'),answer)
        write(self.dest/(name+'-response.json'),response)
        write(self.dest/'paid-usage.json',{'calls':[{'name':name,'requestHash':fingerprint(job),
            'responseHash':fingerprint(response),'responseRef':ref,'verifiedSourceHash':fingerprint(self.evidence),
            'sourceArchiveHash':self.evidence['archive']['sha256']}]})
        return answer

    def test_referenced_review_passes_and_rejects_unresolvable_evidence(self):
        self.prepare_current()
        self.settle_prepared()
        self.assertTrue(self.gate(review.review_artifact('projected'))['passed'])
        answer = read(self.dest/'projected-decisions.json')
        answer['records'][0]['evidence'] = ['imaginary:sense']
        response = read(self.dest/'projected-response.json')
        response['choices'][0]['message']['content'] = json.dumps(answer)
        from tooling.production.evidence import EvidenceStore
        call = read(self.dest/'paid-usage.json')['calls'][0]
        call.update(responseHash=fingerprint(response),responseRef=EvidenceStore(self.dest.parent/'evidence-store').put(response))
        write(self.dest/'projected-decisions.json',answer)
        write(self.dest/'projected-response.json',response)
        write(self.dest/'paid-usage.json',{'calls':[call]})
        with self.assertRaises(ValueError): review.review_artifact('projected')

    def test_shared_resolution_requires_current_rule_and_entry_judgments(self):
        from tooling.production.resolutions import save_resolution, decision_hash
        original = {'unit':self.unit,'inputHash':self.digest,'verdict':'dispute',
                    'reason':'Required object absent.','evidence':['dictionary:0:sense:0']}
        folder = self.dest.parent/'review-evidence'
        folder.mkdir()
        reviewer = {'kind':'account-subagent','model':'synthetic-independent','effort':'low'}
        write(folder/'original.json',{'reviewer':reviewer,'decisions':[original]})
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])
        resolution = {'version':1,'id':'required-object','construction':'required-object-complement',
            'correction':{'english':'The selected transitive sense needs an open object.'},
            'dependencies':{},'sourceEvidence':[{'snapshot':self.evidence,'lemma':'hablar','senseIds':[]}],
            'cases':{'positive':[{'entry_id':self.record['entry_id'],'reason':'selected transitive sense'}],
                     'boundary':[{'lemma':'sleep','reason':'intransitive sense'}]},
            'members':[{'entry_id':self.record['entry_id'],'inputHash':self.digest,
                        'originalDisputes':[decision_hash(original)],
                        'membership':{'kind':'reviewed'},
                        'evidence':['source:0']}]}
        saved = save_resolution(folder.parent,resolution)
        rule_hash = saved['resolutionHash']
        approval = {'unit':self.unit,'inputHash':self.digest,'verdict':'pass',
                    'reason':'Reviewed selected sense and arguments against the shared correction.',
                    'evidence':['source:0'],'sharedResolutions':{'required-object':rule_hash}}
        write(folder/'entry.json',{'reviewer':reviewer,'decisions':[approval]})
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])
        rule = {'unit':'resolution:required-object','inputHash':rule_hash,'verdict':'pass',
                'reason':'Correction and positive/boundary scope agree with the cited evidence.',
                'evidence':['source:0']}
        write(folder/'rule.json',{'reviewer':reviewer,'decisions':[rule]})
        membership = {**rule,'unit':'membership:required-object:'+self.record['entry_id'],
                      'inputHash':fingerprint({'resolutionHash':rule_hash,'member':resolution['members'][0]}),
                      'reason':'The selected transitive sense belongs to the required-object correction.'}
        write(folder/'membership.json',{'reviewer':reviewer,'decisions':[membership]})
        write(folder.parent/'lexicon.json',{'records':[self.record]})
        gate = reviews_for(folder.parent,{self.unit:self.digest})
        self.assertTrue(gate['passed'],gate)
        self.assertEqual(1,len(gate['resolvedDisputes']))
        self.assertEqual(original['reason'],read(folder/'original.json')['decisions'][0]['reason'])
        from tooling.production.evidence import EvidenceStore
        store = EvidenceStore(folder.parent/'evidence-store')
        definition = store.get(saved['definitionRef'])
        source_path = store.path(definition['sourceEvidence'][0]['sourceRef'])
        source_bytes = source_path.read_bytes(); source_path.unlink()
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])
        source_path.write_bytes(source_bytes)
        manifest = folder.parent/'resolutions/required-object.json'
        contents = manifest.read_bytes(); manifest.unlink()
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])
        manifest.write_bytes(contents)
        import copy
        omitted = copy.deepcopy(resolution); omitted['members'][0]['entry_id'] = 'es:entry-99999'
        with self.assertRaises(ValueError): save_resolution(folder.parent,omitted,replace=True)
        resolution['correction']['english'] = 'Changed correction requires fresh approval.'
        save_resolution(folder.parent,resolution,replace=True)
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])
        # An unrelated unchanged lexical approval stays valid.
        other = {**approval,'unit':'lexical:es:entry-00002'}
        other.pop('sharedResolutions')
        write(folder/'unrelated.json',{'reviewer':reviewer,'decisions':[other]})
        self.assertTrue(reviews_for(folder.parent,{other['unit']:self.digest})['passed'])

    def replace_prepared_answer(self, answer, finish='stop'):
        from tooling.production.evidence import EvidenceStore
        response = {'model':review.paid.MODEL,'choices':[{'finish_reason':finish,'message':{'content':json.dumps(answer)}}]}
        call = read(self.dest/'paid-usage.json')['calls'][0]
        call.update(responseHash=fingerprint(response),responseRef=EvidenceStore(self.dest.parent/'evidence-store').put(response))
        write(self.dest/'projected-decisions.json',answer)
        write(self.dest/'projected-response.json',response)
        write(self.dest/'paid-usage.json',{'calls':[call]})

    def test_batched_outcomes_remain_individual_and_incomplete_groups_never_promote(self):
        import copy
        self.record['gloss_overrides'] = {}
        other = copy.deepcopy(self.record)
        other['entry_id'] = 'es:entry-00002'
        self.prepare_current([self.record,other])
        answer = self.settle_prepared()
        answer['records'][1].update(verdict='pending',reason='The selected sense needs a complement not established by this source.')
        self.replace_prepared_answer(answer)
        artifact = review.review_artifact('projected')
        self.assertEqual([self.record['entry_id']],[d['unit'].removeprefix('lexical:') for d in artifact['decisions']])
        self.assertEqual(['es:entry-00002'],[p['entry_id'] for p in artifact['pending']])
        for defect in ('missing','extra','duplicate','stale','malformed','truncated'):
            with self.subTest(defect=defect):
                broken = copy.deepcopy(answer)
                if defect == 'missing': broken['records'].pop()
                elif defect == 'extra': broken['records'].append({**broken['records'][0],'entry_id':'es:entry-99999'})
                elif defect == 'duplicate': broken['records'][1] = broken['records'][0]
                elif defect == 'stale': broken['records'][0]['inputHash'] = 'b'*64
                elif defect == 'malformed': broken['records'][0]['reason'] = ''
                self.replace_prepared_answer(broken,'length' if defect == 'truncated' else 'stop')
                with self.assertRaises((ValueError,KeyError)): review.review_artifact('projected')

    def test_missing_or_mutated_objects_prevent_review_acceptance(self):
        from tooling.production.evidence import EvidenceStore
        self.prepare_current()
        self.settle_prepared()
        store = EvidenceStore(self.dest.parent/'evidence-store')
        manifest = read(self.dest/'projected-job.json')
        evidence = store.get(manifest['evidenceRef'])
        bindings = store.get(manifest['bindingsRef'])
        call = read(self.dest/'paid-usage.json')['calls'][0]
        refs = [manifest['bodyRef'],evidence['entries']['hablar'][0],
                bindings['context']['rules'],call['responseRef']]
        for ref in refs:
            for defect in ('missing','changed'):
                with self.subTest(ref=ref,defect=defect):
                    path = store.path(ref)
                    original = path.read_bytes()
                    if defect == 'missing': path.unlink()
                    else: path.write_bytes(b'{}')
                    with self.assertRaises((ValueError,OSError)): review.review_artifact('projected')
                    path.write_bytes(original)
        self.assertTrue(self.gate(review.review_artifact('projected'))['passed'])

    def test_repeated_context_is_stored_once_and_failed_publication_leaves_no_job(self):
        self.prepare_current()
        from tooling.production.evidence import save_job
        job = review.paid.load_job(self.dest,'projected')
        save_job(self.dest,'second',job,self.evidence)
        first = read(self.dest/'projected-job.json')
        second = read(self.dest/'second-job.json')
        self.assertEqual(first['bodyRef'],second['bodyRef'])
        self.assertEqual(first['evidenceRef'],second['evidenceRef'])
        self.assertEqual(first['bindingsRef'],second['bindingsRef'])
        from tooling.corpus.common import canonical
        context_bytes = canonical(self.context['rules'])
        self.assertEqual(1,sum(p.read_bytes() == context_bytes for p in
            (self.dest.parent/'evidence-store').rglob('*') if p.is_file()))
        job['body']['messages'][0]['content'] += ' A distinct request.'
        with patch('os.link',side_effect=OSError('fixture disk full')):
            with self.assertRaises(OSError): save_job(self.dest,'interrupted',job,self.evidence)
        self.assertFalse((self.dest/'interrupted-job.json').exists())
        self.assertEqual(review.paid.request_bytes(self.dest,first),review.paid.request_bytes(self.dest,second))

    def test_dispatch_materializes_exact_bytes_and_preserves_cost_and_no_retry(self):
        import io
        from types import SimpleNamespace
        self.prepare_current()
        self.settle_prepared()
        answer = read(self.dest/'projected-decisions.json')
        response = {'model':review.paid.MODEL,'choices':[{'finish_reason':'stop','message':{'content':json.dumps(answer)}}],
                    'usage':{'prompt_tokens':100,'completion_tokens':30,'prompt_tokens_details':{'cached_tokens':40}}}
        raw = json.dumps(response,indent=3).encode()
        write(self.dest/'paid-usage.json',{'priorTicketSpendUSD':0,'calls':[]})
        requests = []
        def send(request, timeout):
            requests.append(request.data)
            return io.BytesIO(raw)
        with patch.object(review.paid,'build_opener',return_value=SimpleNamespace(open=send)), patch.object(review.paid,'umans_key',return_value='fixture'):
            review.paid.dispatch('projected')
            with self.assertRaises(FileExistsError): review.paid.dispatch('projected')
        self.assertEqual([review.paid.request_bytes(self.dest,read(self.dest/'projected-job.json'))],requests)
        call = read(self.dest/'paid-usage.json')['calls'][0]
        self.assertAlmostEqual(0.00002812,call['actualCostUSD'])
        from tooling.production.evidence import EvidenceStore
        self.assertEqual(raw,EvidenceStore(self.dest.parent/'evidence-store').bytes(call['responseRef']))
        self.assertTrue(review.review_artifact('projected')['decisions'])

    def test_new_generation_contract_uses_separate_cohort_receipts_and_retains_full_source(self):
        import copy
        self.prepare_current()
        root = self.base/'repo'
        for name,(ticket,start,stop) in review.paid.COHORTS.items():
            with self.subTest(cohort=name):
                dest = self.dest.parent/name
                dest.mkdir(exist_ok=True)
                write(root/'corpus/inventory.json',{'entries':[
                    *[{'id':'unused','lemma':'unused'} for _ in range(start)],
                    {'id':self.record['entry_id'],'lemma':'hablar'}]})
                source = copy.deepcopy(self.evidence)
                source['entries']['hablar'][0]['sourceEntry']['forms'] = [{'form':'hablo'}]
                source['entries']['hablar'][0]['sourceEntry']['senses'][0]['raw_tags'] = ['formal and regional']
                with patch.object(review.paid,'ROOT',root), patch.object(review.paid,'DEST',dest), patch.object(review.paid,'_pinned_dictionary',return_value=source):
                    manifest = review.paid.prepare(['hablar'],'new-generation')
                    job = review.paid.load_job(dest,'new-generation')
                    self.assertEqual(ticket,job['ticket'])
                    self.assertEqual(2,job['generationVersion'])
                    item = review.paid.request_records(job)[0]
                    self.assertNotIn('forms',item['dictionary'][0])
                    self.assertEqual(['formal and regional'],item['dictionary'][0]['senses'][0]['raw_tags'])
                    self.assertEqual(source,review.paid.load_evidence(dest,manifest,'new-generation'))
                    with self.assertRaises(ValueError): review.paid.prepare(['hablar'],'new-generation')

    def test_ambiguous_projection_retains_competing_evidence_and_review_excludes_reasoning(self):
        self.record['senses'] = [{'id':'selected','meaning':'to speak'}]
        self.record['sense_ambiguity'] = True
        self.record['generator_reasoning'] = 'SECRET GENERATOR ARGUMENT'
        self.record['prior_verdicts'] = 'SECRET PRIOR APPROVAL'
        source = self.evidence['entries']['hablar'][0]['sourceEntry']
        source['senses'] = [{'id':'selected','glosses':['to speak']},
                            {'id':'competing','glosses':['conflicting interpretation'],'raw_tags':['rare and transitive']}]
        self.prepare_current()
        job = review.paid.load_job(self.dest,'projected')
        content = job['body']['messages'][1]['content']
        senses = json.loads(content)['records'][0]['dictionary'][0]['senses']
        self.assertEqual(['selected','competing'],[s['id'] for s in senses])
        self.assertNotIn('SECRET',content)
        self.assertNotIn('targetedReviewRequired',content)

    def test_dangling_resolution_cannot_approve_a_corrected_entry_with_a_stale_dispute(self):
        folder = self.dest.parent/'review-evidence'
        folder.mkdir()
        decision = {'unit':self.unit,'inputHash':self.digest,'verdict':'pass',
                    'reason':'Correction reviewed.','evidence':['source:0'],'sharedResolutions':{'missing':'a'*64}}
        original = {**decision,'inputHash':'b'*64,'verdict':'dispute','reason':'Original defect.'}
        original.pop('sharedResolutions')
        write(folder/'fixture.json',{'reviewer':{'kind':'account-subagent','model':'independent-fixture','effort':'low'},
                                    'decisions':[original,decision]})
        self.assertFalse(reviews_for(folder.parent,{self.unit:self.digest})['passed'])

    def test_shared_source_snapshots_are_visible_once_without_prior_verdicts(self):
        from tooling.production.resolutions import save_resolution
        self.prepare_current()
        root = self.base/'repo'
        resolution = {'version':1,'id':'shared-scope','construction':'required-object-complement',
            'correction':{'scope':'Retain required arguments.'},'dependencies':{},
            'sourceEvidence':[{'snapshot':self.evidence,'lemma':'hablar','senseIds':[]}],
            'cases':{'positive':[{'entry_id':self.record['entry_id']}],'boundary':[{'lemma':'sleep'}]},
            'members':[{'entry_id':self.record['entry_id'],'inputHash':self.digest,
                        'originalDisputes':['b'*64],'membership':{'kind':'reviewed'},'evidence':['source:0']}]}
        with patch.object(review.paid,'ROOT',root), patch.object(review.paid,'_pinned_dictionary',return_value=self.evidence):
            save_resolution(root/'corpus/production',resolution)
            # Production jobs and resolutions share one evidence store; the fixture's
            # destination is copied to the repository's canonical production root.
            import shutil
            shutil.copytree(root/'corpus/production/evidence-store',self.dest.parent/'evidence-store',dirs_exist_ok=True)
            review.prepare('generation','shared-projected',[self.record['entry_id']])
        loaded = review.paid.load_job(self.dest,'shared-projected')
        payload = json.loads(loaded['body']['messages'][1]['content'])
        self.assertEqual(1,len(payload['shared']['sourceSnapshots']))
        self.assertEqual(self.evidence,next(iter(payload['shared']['sourceSnapshots'].values())))
        self.assertIn('shared-scope',payload['records'][0]['constructionReferences'])
        self.assertNotIn('originalDisputes',loaded['body']['messages'][1]['content'])
        self.settle_prepared(name='shared-projected')
        artifact = review.review_artifact('shared-projected')
        self.assertEqual([],artifact['decisions'])
        self.assertTrue(artifact['pending'][0]['targetedReviewRequired'])

    def test_sampling_uses_stable_identity(self):
        self.assertEqual(1,sum(review.sampled('es:entry-'+str(i).zfill(5)) for i in range(1,21)))

    def test_large_shared_voseo_evidence_can_be_reviewed_with_bound_relevant_forms(self):
        from tooling.production.resolutions import save_resolution
        import copy
        import shutil
        self.prepare_current()
        root = self.base/'repo'
        snapshot = copy.deepcopy(self.evidence)
        source = snapshot['entries']['hablar'][0]['sourceEntry']
        source['forms'] = ([{'form':'irrelevant-'+str(i),'tags':['first-person','present']} for i in range(3000)]
                           + [{'form':'hablés','tags':['second-person','singular','voseo','present','subjunctive']}])
        snapshot['entries']['hablar'][0]['lineSha256'] = fingerprint(source)
        resolution = {'version':1,'id':'shared-voseo','construction':'rioplatense-voseo-alternatives',
            'correction':{'scope':'Review vos present subjunctive and negative commands.'},'dependencies':{},
            'sourceEvidence':[{'snapshot':snapshot,'lemma':'hablar','senseIds':[]}],
            'cases':{'positive':[{'entry_id':self.record['entry_id']}],'boundary':[{'lemma':'sleep'}]},
            'members':[{'entry_id':self.record['entry_id'],'inputHash':self.digest,
                        'originalDisputes':['b'*64],'membership':{'kind':'reviewed'},'evidence':['source:0']}]}
        with patch.object(review.paid,'ROOT',root):
            with patch.object(review.paid,'_pinned_dictionary',return_value=snapshot):
                save_resolution(root/'corpus/production',resolution)
            shutil.copytree(root/'corpus/production/evidence-store',self.dest.parent/'evidence-store',dirs_exist_ok=True)
            with patch.object(review.paid,'_pinned_dictionary',return_value=self.evidence):
                review.prepare('generation','large-shared',[self.record['entry_id']])
        job = review.paid.load_job(self.dest,'large-shared')
        self.assertEqual(5,job['reviewVersion'])
        content = job['body']['messages'][1]['content']
        self.assertLessEqual(len(content.encode()),48000)
        self.assertIn('hablés',content)
        self.assertNotIn('irrelevant-2999',content)
        self.settle_prepared(name='large-shared')
        artifact = review.review_artifact('large-shared')
        self.assertEqual([],artifact['decisions'])
        self.assertTrue(artifact['pending'][0]['targetedReviewRequired'])


if __name__ == '__main__':
    unittest.main()
