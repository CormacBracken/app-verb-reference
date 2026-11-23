"""Linked dictionary records at the saved production batch boundary."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.corpus.common import read, write
from tooling.production import enrichment as paid
from tooling.production.evidence import load_evidence, load_job


class LinkedEvidenceBatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dest = self.root / 'corpus/production/highest-frequency'
        self.dest.mkdir(parents=True)
        for key, value in [('ROOT', self.root), ('DEST', self.dest)]:
            p = patch.object(paid, key, value); p.start(); self.addCleanup(p.stop)
        self.entries = [{'id':'es:entry-00001','lemma':'irse'},
                        {'id':'es:entry-00002','lemma':'irse2'}]
        write(self.root/'corpus/inventory.json', {'entries':self.entries})
        self.records = [
            {'word':'irse','pos':'verb','senses':[{'id':'s1','form_of':[{'word':'ir'}],
                                                   'related':[{'word':'unrelated-noun'}]},
                                                       {'id':'s2','alt_of':[{'word':'partir'}]}]},
            {'word':'irse2','pos':'verb','senses':[{'id':'s3','form_of':[{'word':'missing'}]},
                                                        {'id':'s4','form_of':[{'word':'dudar'}]}]},
            {'word':'ir','pos':'verb','senses':[{'id':'i1','glosses':['go']}]},
            {'word':'partir','pos':'verb','senses':[{'id':'p1','glosses':['leave']}]},
            {'word':'dudar','pos':'verb','senses':[{'id':'d1'}]},
            {'word':'dudar','pos':'verb','senses':[{'id':'d2'}]},
        ]
        path = self.root/'archive.gz'
        with gzip.open(path,'wt',encoding='utf-8') as f:
            for record in self.records: f.write(json.dumps(record,ensure_ascii=False)+'\n')
        self.archive = {'path':'archive.gz','sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'bytes':path.stat().st_size}
        write(self.dest.parent/'sources.json', {'sources':[{'id':'kaikki-Spanish-local','archive':self.archive}]})
        paid._pinned_dictionary.cache_clear()
        self.addCleanup(paid._pinned_dictionary.cache_clear)

    def test_preparation_saves_verified_linked_records_and_unresolved_links(self):
        paid.prepare(['irse','irse2'], 'linked')
        job = load_job(self.dest,'linked')
        evidence = load_evidence(self.dest,job,'linked')
        self.assertEqual({'irse','irse2','ir','partir','dudar'},set(evidence['entries']))
        self.assertEqual(['verified','verified'], [x['status'] for x in evidence['links']['irse']])
        self.assertEqual(['missing','ambiguous'], [x['status'] for x in evidence['links']['irse2']])
        self.assertEqual(['s1','s2'],[x['senseId'] for x in evidence['links']['irse']])
        payload = json.loads(job['body']['messages'][1]['content'])
        self.assertEqual({'ir','partir'}, {x['word'] for x in payload[0]['linkedDictionary']})
        self.assertEqual(['missing','ambiguous'], [x['status'] for x in payload[1]['linkedEvidence']])
        paid.verify_dictionary_evidence(evidence)
        evidence['entries']['ir'][0]['sourceEntry']['senses'][0]['glosses'] = ['invented']
        with self.assertRaises(ValueError): paid.verify_dictionary_evidence(evidence)

    def test_reuses_verified_evidence_across_batches(self):
        paid.prepare(['irse'], 'first')
        with patch.object(paid, 'extract', side_effect=AssertionError('unexpected archive scan')):
            paid.prepare(['irse'], 'second')
        one = read(self.dest/'first-job.json'); two = read(self.dest/'second-job.json')
        self.assertEqual(one['evidenceRef'], two['evidenceRef'])

    def test_reuse_rejects_changed_archive_bytes(self):
        paid.prepare(['irse'], 'first')
        job = load_job(self.dest,'first')
        evidence = load_evidence(self.dest,job,'first')
        with (self.root/'archive.gz').open('ab') as stream:
            stream.write(b'changed')
        with self.assertRaisesRegex(ValueError,'archive changed'):
            paid.verify_dictionary_evidence(evidence)
