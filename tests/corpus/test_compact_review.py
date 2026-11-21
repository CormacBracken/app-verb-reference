"""Paid independent review at the production approval boundary."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.corpus.common import fingerprint, write
from tooling.production import compact_review as review
from tooling.production.runner import reviews_for


class CompactReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.dest = self.base/'paid'
        self.dest.mkdir()
        self.patch = patch.object(review.paid, 'DEST', self.dest)
        self.patch.start(); self.addCleanup(self.patch.stop)
        self.name = 'independent-test'
        self.unit = 'lexical:es:entry-00001'
        self.digest = 'a'*64
        self.payload = [{'entry_id':'es:entry-00001','inputHash':self.digest,
                         'targetedReviewRequired':False}]
        self.answer = {'records':[{'entry_id':'es:entry-00001','inputHash':self.digest,
                        'verdict':'pass','reason':'Selected sense and diagnostic forms agree.',
                        'evidence':['Supplied dictionary sense and command diagnostics.']}]}
        self.job = {'purpose':'independent-compact-review','ticket':'app-5u1.2.2.5',
                    'endpoint':review.paid.ENDPOINT,'body':{
            'model':review.paid.MODEL,'reasoning_effort':'low','messages':[
                {'role':'system','content':review.PROMPT},
                {'role':'user','content':json.dumps(self.payload)}]},'evidenceHash':fingerprint({})}
        self.save()

    def save(self):
        write(self.dest/(self.name+'-job.json'),self.job)
        write(self.dest/'paid-usage.json',{'calls':[{'name':self.name,'requestHash':fingerprint(self.job)}]})
        write(self.dest/(self.name+'-evidence.json'),{})
        write(self.dest/(self.name+'-decisions.json'),self.answer)
        write(self.dest/(self.name+'-response.json'),{'model':review.paid.MODEL,'choices':[
            {'finish_reason':'stop','message':{'content':json.dumps(self.answer)}}]})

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
        self.payload[0]['targetedReviewRequired'] = True
        self.job['body']['messages'][1]['content'] = json.dumps(self.payload)
        self.save()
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

    def test_sampling_uses_stable_identity(self):
        self.assertEqual(1,sum(review.sampled('es:entry-'+str(i).zfill(5)) for i in range(1,21)))


if __name__ == '__main__':
    unittest.main()
