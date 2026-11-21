"""Prepare-only regular source-gap adapter at the unmatched/runner boundary."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.corpus.common import fingerprint, read, write
from tooling.production import enrichment as paid, unmatched
from tooling.production import unmatched_regular as adapter
from tooling.production.runner import expand_production_entry, mechanical, reviews_for, input_units

ROOT = Path(__file__).resolve().parents[2]


class UnmatchedRegularTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dest = self.root / 'corpus/production/highest-frequency'
        self.dest.mkdir(parents=True)
        for key, value in [('ROOT', self.root), ('DEST', self.dest)]:
            p = patch.object(paid, key, value)
            p.start(); self.addCleanup(p.stop)
        self.identity = 'es:entry-00001'
        self.entry = {'id': self.identity, 'lemma': 'hablar', 'count': 123}
        write(self.root / 'corpus/inventory.json', {'entries': [self.entry]})
        inputs = self.dest.parent
        write(inputs / 'matches.json', {'entries': [{**self.entry, 'status': 'source-gap'}]})
        write(inputs / 'lexicon.json', {'records': []})
        write(inputs / 'unmatched-assignments.json', {'schemaVersion': 1, 'assignments': []})
        write(self.dest / 'routine-selection.json', {'pending': [{**self.entry,
            'reason': 'non-exact source assignment pending'}]})
        for name in ('rules', 'templates'):
            write(inputs / (name + '.json'), read(ROOT / 'corpus/production' / (name + '.json')))
        write(self.root / 'corpus/requirements.json', read(ROOT / 'corpus/requirements.json'))
        self.proposal = {'entry_id': self.identity, 'lemma': 'hablar',
            'english': {'base': 'speak', 'third': 'speaks', 'past': 'spoke',
                        'participle': 'spoken', 'gerund': 'speaking'},
            'senses': [{'id': 'core', 'meaning': 'to speak'}], 'usage_restrictions': [], 'unresolved': []}
        self.head = {'name': 'es-verb', 'args': {}, 'expansion':
            'hablar (first-person singular present hablo, first-person singular preterite hablé, past participle hablado)'}
        self.source = {'word': 'hablar', 'pos': 'verb', 'head_templates': [self.head],
                       'senses': [{'glosses': ['to speak'], 'tags': ['intransitive']}]}
        self.archive = {'path': 'fixture.gz', 'sha256': 'a' * 64}
        write(inputs / 'sources.json', {'sources': [{'id': 'kaikki-Spanish-local', 'archive': self.archive}]})
        self.evidence = {'archive': self.archive, 'entries': {'hablar': [
            {'jsonlLine': 1, 'lineSha256': fingerprint(self.source), 'sourceEntry': self.source}]}}
        p = patch.object(paid, '_pinned_dictionary', side_effect=lambda *_: copy.deepcopy(self.evidence))
        p.start(); self.addCleanup(p.stop)

    def save(self, proposals=None, requested=None):
        proposals = proposals if proposals is not None else [self.proposal]
        requested = requested if requested is not None else [{'entry_id': self.identity, 'lemma': 'hablar',
            'dictionary': [{'senses': self.source['senses'], 'head_templates': self.source['head_templates']}]}]
        job = {'body': {'messages': [{}, {'content': json.dumps(requested)}]},
               'evidenceHash': fingerprint(self.evidence)}
        response = {'model': paid.MODEL, 'choices': [{'finish_reason': 'stop',
                    'message': {'content': json.dumps({'records': proposals})}}]}
        for suffix, data in [('job', job), ('evidence', self.evidence), ('decisions', {'records': proposals}),
                             ('response', response)]:
            write(self.dest / ('fixture-' + suffix + '.json'), data)
        write(self.dest / 'paid-usage.json', {'calls': [{'name': 'fixture', 'requestHash': fingerprint(job),
            'status': 'response saved', 'responseHash': fingerprint(response),
            'verifiedSourceHash': fingerprint(self.evidence), 'sourceArchiveHash': self.archive['sha256']}]})

    def test_prepares_explicit_inference_with_279_cells_and_no_approval_or_mutation(self):
        self.save()
        originals = {p: p.read_bytes() for p in self.root.rglob('*.json')}
        artifact = adapter.prepare('fixture')
        assignments = read(artifact)
        self.assertEqual([], assignments['rejected'])
        record, = unmatched.generate_records(self.root, artifact)
        self.assertEqual('inferred', record['provenance']['kind'])
        self.assertEqual('ready_for_independent_review', record['status'])
        self.assertEqual(self.proposal, assignments['assignments'][0]['originalProposal'])
        rules = read(self.dest.parent / 'rules.json'); templates = read(self.dest.parent / 'templates.json')
        requirements = read(self.root / 'corpus/requirements.json')
        result = expand_production_entry(record, requirements, rules, templates)
        self.assertEqual([], result['unresolved'])
        self.assertEqual(279, len(result['candidate']['detail']['cells']))
        self.assertEqual([], mechanical(self.entry, result['candidate'], requirements['build']['requiredUses']))
        self.assertFalse(reviews_for(self.dest.parent, input_units(record, rules, templates, requirements))['passed'])
        for path, contents in originals.items():
            self.assertEqual(contents, path.read_bytes(), str(path))
        self.assertEqual([], unmatched.generate_records(self.root))
        saved_bytes = artifact.read_bytes()
        with self.assertRaises(FileExistsError):
            adapter.prepare('fixture')
        self.assertEqual(saved_bytes, artifact.read_bytes())
        self.assertFalse(list(self.dest.glob('.*.tmp')))

    def test_unsupported_or_uncertain_evidence_preserves_original_proposals(self):
        baseline = copy.deepcopy(self.source)
        cases = [
            ('missing diagnostics', lambda: self.source.update(head_templates=[])),
            ('irregular diagnostic', lambda: self.head.update(expansion=self.head['expansion'].replace('hablé', 'DIFFERENT'))),
            ('alternative diagnostic', lambda: self.head.update(expansion=self.head['expansion'].replace('hablo,', 'hablo or OTHER,'))),
            ('template arguments', lambda: self.head.update(args={'1': 'other'})),
            ('multiple templates', lambda: self.source['head_templates'].append(copy.deepcopy(self.head))),
            ('restricted sense', lambda: self.source['senses'][0].update(tags=['impersonal'])),
            ('open uncertainty', lambda: self.proposal.update(unresolved=['Sense needs further evidence'])),
            ('restricted proposal', lambda: self.proposal.update(usage_restrictions=['Restricted personal scope'])),
            ('existing record', lambda: write(self.dest.parent / 'lexicon.json', {'records': [{'entry_id': self.identity}]})),
        ]
        for label, change in cases:
            with self.subTest(label=label):
                self.source.clear(); self.source.update(copy.deepcopy(baseline))
                self.head = self.source['head_templates'][0]
                self.proposal.update(unresolved=[], usage_restrictions=[])
                write(self.dest.parent / 'lexicon.json', {'records': []})
                change(); self.save()
                artifact = adapter.prepare('fixture')
                saved = read(artifact)
                self.assertEqual([], saved['assignments'])
                self.assertEqual(self.proposal, saved['rejected'][0]['originalProposal'])
                self.assertTrue(saved['rejected'][0]['reason'])
                artifact.unlink()

    def test_batch_identity_tampering_or_stale_frequency_aborts_without_artifact(self):
        baseline = copy.deepcopy(self.proposal)
        for label in ('duplicate', 'extra', 'missing', 'wrong lemma', 'wrong id', 'stale frequency', 'not pending', 'exact match'):
            with self.subTest(label=label):
                self.proposal = copy.deepcopy(baseline)
                proposals = [self.proposal]
                write(self.dest / 'routine-selection.json', {'pending': [{**self.entry,
                    'reason': 'non-exact source assignment pending'}]})
                write(self.dest.parent / 'matches.json', {'entries': [{**self.entry, 'status': 'source-gap'}]})
                if label == 'duplicate': proposals.append(copy.deepcopy(self.proposal))
                if label == 'extra': proposals.append({**self.proposal, 'entry_id': 'es:entry-99999'})
                if label == 'missing': proposals = []
                if label == 'wrong lemma': self.proposal['lemma'] = 'other'
                if label == 'wrong id': self.proposal['entry_id'] = 'es:entry-99999'
                if label == 'stale frequency':
                    write(self.dest / 'routine-selection.json', {'pending': [{**self.entry, 'count': 999,
                        'reason': 'non-exact source assignment pending'}]})
                if label == 'not pending': write(self.dest / 'routine-selection.json', {'pending': []})
                if label == 'exact match':
                    write(self.dest.parent / 'matches.json', {'entries': [{**self.entry, 'status': 'exact-match'}]})
                self.save(proposals)
                with self.assertRaises(ValueError): adapter.prepare('fixture')
                self.assertFalse((self.dest / 'fixture-unmatched-assignments.json').exists())

    def test_saved_evidence_or_answer_tampering_is_rejected_by_receipt_boundary(self):
        for suffix in ('evidence', 'decisions'):
            with self.subTest(suffix=suffix):
                self.save()
                path = self.dest / ('fixture-' + suffix + '.json')
                changed = read(path)
                changed['tampered'] = True
                write(path, changed)
                with self.assertRaises(ValueError): adapter.prepare('fixture')
                self.assertFalse((self.dest / 'fixture-unmatched-assignments.json').exists())

    def test_duplicate_requested_id_or_unbound_dictionary_headword_aborts(self):
        self.save(requested=[{'entry_id': self.identity, 'lemma': 'hablar',
            'dictionary': [{'senses': self.source['senses'], 'head_templates': self.source['head_templates']}]}] * 2)
        with self.assertRaises(ValueError): adapter.prepare('fixture')
        self.source['word'] = 'other'
        self.save()
        with self.assertRaises(ValueError): adapter.prepare('fixture')

    def test_assignment_replay_rechecks_current_inventory_frequency(self):
        self.save()
        artifact = adapter.prepare('fixture')
        write(self.root / 'corpus/inventory.json', {'entries': [{**self.entry, 'count': 124}]})
        with self.assertRaisesRegex(ValueError, 'measured inventory identity'):
            unmatched.generate_records(self.root, artifact)

    def test_unsupported_endings_are_retained_as_rejections(self):
        for lemma in ('hablcar', 'hablgar', 'hablzar', 'habliar', 'habluar', 'habler', 'hablir', 'hablarse'):
            with self.subTest(lemma=lemma):
                self.entry['lemma'] = lemma
                self.proposal['lemma'] = lemma
                self.source['word'] = lemma
                self.evidence['entries'] = {lemma: [{'jsonlLine': 1,
                    'lineSha256': fingerprint(self.source), 'sourceEntry': self.source}]}
                write(self.root / 'corpus/inventory.json', {'entries': [self.entry]})
                write(self.dest / 'routine-selection.json', {'pending': [{**self.entry,
                    'reason': 'non-exact source assignment pending'}]})
                requested = [{'entry_id': self.identity, 'lemma': lemma, 'dictionary': [
                    {'senses': self.source['senses'], 'head_templates': self.source['head_templates']}]}]
                self.save(requested=requested)
                artifact = adapter.prepare('fixture')
                saved = read(artifact)
                self.assertEqual([], saved['assignments'])
                self.assertIn('Outside conservative', saved['rejected'][0]['reason'])
                artifact.unlink()

    def test_missing_paid_receipt_aborts_without_artifact(self):
        self.save()
        write(self.dest / 'paid-usage.json', {'calls': []})
        with self.assertRaisesRegex(ValueError, 'Unbound generation request'):
            adapter.prepare('fixture')
        self.assertFalse((self.dest / 'fixture-unmatched-assignments.json').exists())

    def test_explicit_selected_reflexive_scope_stays_rejected(self):
        for field, text in (('meaning', 'to speak (reflexive)'),
                            ('meaning', 'pronominal personal use'),
                            ('meaning', 'hablarse selected sense'),
                            ('base', 'speak to oneself')):
            with self.subTest(field=field, text=text):
                self.proposal['senses'] = [{'id': 'core', 'meaning': 'to speak'}]
                self.proposal['english']['base'] = 'speak'
                if field == 'meaning': self.proposal['senses'][0][field] = text
                else: self.proposal['english'][field] = text
                self.save()
                artifact = adapter.prepare('fixture')
                result = read(artifact)
                self.assertEqual([], result['assignments'])
                self.assertIn('reflexive', result['rejected'][0]['reason'])
                self.assertEqual(self.proposal, result['rejected'][0]['originalProposal'])
                artifact.unlink()

    def test_ordinary_usage_notes_are_preserved_without_granting_approval(self):
        notes = ['Transitive; an object is supplied in the learner phrase.',
                 'Selected common learner sense; other senses require separate review.']
        self.proposal['usage_restrictions'] = notes
        self.save()
        artifact = adapter.prepare('fixture')
        result = read(artifact)
        self.assertEqual([], result['rejected'])
        record, = unmatched.generate_records(self.root, artifact)
        self.assertEqual(notes, record['usage_restrictions'])
        self.assertEqual(self.proposal, result['assignments'][0]['originalProposal'])
        self.assertEqual('inferred', record['provenance']['kind'])
        self.assertEqual('ready_for_independent_review', record['status'])
        rules = read(self.dest.parent / 'rules.json'); templates = read(self.dest.parent / 'templates.json')
        requirements = read(self.root / 'corpus/requirements.json')
        expanded = expand_production_entry(record, requirements, rules, templates)
        self.assertEqual([], expanded['unresolved'])
        self.assertEqual(279, len(expanded['candidate']['detail']['cells']))
        self.assertEqual([], mechanical(self.entry, expanded['candidate'], requirements['build']['requiredUses']))
        self.assertFalse(reviews_for(self.dest.parent, input_units(record, rules, templates, requirements))['passed'])

    def test_explicit_grammatical_restriction_notes_remain_rejected(self):
        for note in ('Reflexive personal use.', 'Used impersonally.',
                     'Pronominal scope; reflexive clitic required.',
                     'Defective: some forms are unavailable.',
                     'Only third-person singular forms are used.',
                     'No imperative forms are available.',
                     'Stative sense; progressive constructions are incompatible.'):
            with self.subTest(note=note):
                self.proposal['usage_restrictions'] = [note]
                self.save()
                artifact = adapter.prepare('fixture')
                result = read(artifact)
                self.assertEqual([], result['assignments'])
                self.assertEqual(self.proposal, result['rejected'][0]['originalProposal'])
                self.assertTrue(result['rejected'][0]['reason'])
                artifact.unlink()

    def test_source_only_eligibility_prefilter_reuses_adapter_diagnostics(self):
        rules = read(self.dest.parent / 'rules.json')
        original = copy.deepcopy(self.evidence)
        self.assertEqual({'presentYo': 'hablo', 'preteriteYo': 'hablé', 'participle': 'hablado'},
                         adapter.regular_diagnostics('hablar', self.evidence, rules))
        self.assertEqual(original, self.evidence)
        self.source['head_templates'] = []
        with self.assertRaisesRegex(ValueError, 'Dictionary must attest'):
            adapter.regular_diagnostics('hablar', self.evidence, rules)

    def test_raw_dictionary_labels_cannot_bypass_source_eligibility(self):
        baseline = copy.deepcopy(self.source)
        for field, values in (('raw_tags', ['impersonal']), ('raw_tags', ['unrecognized-label']),
                              ('raw_glosses', ['(reflexive) to speak']),
                              ('raw_glosses', ['(dated) to speak']),
                              ('raw_glosses', ['(unrecognized-label to speak'])):
            with self.subTest(field=field, values=values):
                self.source.clear(); self.source.update(copy.deepcopy(baseline))
                self.source['senses'][0][field] = values
                self.save()
                artifact = adapter.prepare('fixture')
                saved = read(artifact)
                self.assertEqual([], saved['assignments'])
                self.assertIn('raw', saved['rejected'][0]['reason'])
                artifact.unlink()
        self.source.clear(); self.source.update(copy.deepcopy(baseline))
        self.source['senses'][0].update(raw_tags=['intransitive'], raw_glosses=['(intransitive) to speak'])
        self.save()
        saved = read(adapter.prepare('fixture'))
        self.assertEqual([], saved['rejected'])
        self.assertEqual(1, len(saved['assignments']))

    def test_coordinated_response_and_decisions_tampering_is_not_a_saved_paid_answer(self):
        self.save()
        changed = copy.deepcopy(self.proposal)
        changed['senses'][0]['meaning'] = 'Changed selected sense'
        decisions = {'records': [changed]}
        response_path = self.dest / 'fixture-response.json'
        response = read(response_path)
        response['choices'][0]['message']['content'] = json.dumps(decisions)
        write(response_path, response)
        write(self.dest / 'fixture-decisions.json', decisions)
        with self.assertRaisesRegex(ValueError, 'response-saved receipt'):
            adapter.prepare('fixture')
        self.assertFalse((self.dest / 'fixture-unmatched-assignments.json').exists())

    def test_each_response_saved_receipt_binding_is_required(self):
        for field in ('responseHash', 'verifiedSourceHash', 'sourceArchiveHash', 'status'):
            with self.subTest(field=field):
                self.save()
                path = self.dest / 'paid-usage.json'
                ledger = read(path)
                ledger['calls'][0][field] = 'changed'
                write(path, ledger)
                with self.assertRaisesRegex(ValueError, 'response-saved receipt'):
                    adapter.prepare('fixture')
                self.assertFalse((self.dest / 'fixture-unmatched-assignments.json').exists())

    def test_partial_temporary_write_never_publishes_or_leaves_artifacts(self):
        self.save()
        destination = self.dest / 'fixture-unmatched-assignments.json'
        before = {path: path.read_bytes() for path in self.dest.iterdir()}
        import tempfile
        original_factory = tempfile.NamedTemporaryFile

        class InterruptedWrite:
            def __init__(self, *args, **kwargs):
                self.stream = original_factory(*args, **kwargs)
                self.name = self.stream.name
            def __enter__(self):
                self.stream.__enter__()
                return self
            def __exit__(self, *args):
                return self.stream.__exit__(*args)
            def write(self, data):
                self.stream.write(data[:17])
                self.stream.flush()
                if destination.exists():
                    raise AssertionError('Partial artifact was published')
                raise OSError('Injected interrupted temporary write')

        with patch.object(adapter.tempfile, 'NamedTemporaryFile', InterruptedWrite):
            with self.assertRaisesRegex(OSError, 'Injected interrupted'):
                adapter.prepare('fixture')
        self.assertFalse(destination.exists())
        self.assertEqual(before, {path: path.read_bytes() for path in self.dest.iterdir()})
        self.assertEqual(destination, adapter.prepare('fixture'))
        self.assertEqual(1, len(read(destination)['assignments']))
