"""Explicit Wiktionary forms for inventory gaps, without generated fallbacks."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from tooling.corpus.common import read, write
from tooling.production import wiki_forms

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz'


def tagged(form, tags, source='conjugation'):
    value = {'form': form, 'tags': tags}
    if source is not None:
        value['source'] = source
    return value


class WikiFormMeasurementTests(unittest.TestCase):
    def fixture(self, directory):
        root = Path(directory)
        write(root / 'corpus/inventory.json', {'entries': [
            {'count': 100, 'id': 'es:existing', 'lemma': 'hablar', 'line': 1},
            {'count': 90, 'id': 'es:form-only', 'lemma': 'comer', 'line': 2},
            {'count': 80, 'id': 'es:gap-1', 'lemma': 'reinventar', 'line': 3},
            {'count': 70, 'id': 'es:gap-2', 'lemma': 'autoengañarse', 'line': 4},
            {'count': 60, 'id': 'es:gap-3', 'lemma': 'coayudar', 'line': 5},
            {'count': 50, 'id': 'es:gap-4', 'lemma': 'sinformas', 'line': 6},
        ]})
        write(root / 'corpus/production/lexicon.json', {'records': [
            {'entry_id': 'es:existing', 'lemma': 'hablar'},
        ]})
        write(root / 'corpus/lean/form-only.json', {'records': [
            {'entry_id': 'es:form-only', 'lemma': 'comer'},
        ]})

        reinventar = [
            tagged('reinvento', ['first-person', 'present', 'singular'], None),
            tagged('reinventé', ['first-person', 'preterite', 'singular'], None),
            tagged('reinventado', ['participle', 'past'], None),
            tagged('no-table-tags', ['table-tags']),
            tagged('es-conj', ['inflection-template']),
            tagged('reinventar', ['infinitive']),
            tagged('reinventando', ['gerund']),
            tagged('reinventado', ['masculine', 'participle', 'past', 'singular']),
            tagged('reinventada', ['feminine', 'participle', 'past', 'singular']),
            tagged('reinventados', ['masculine', 'participle', 'past', 'plural']),
            tagged('reinventadas', ['feminine', 'participle', 'past', 'plural']),
            tagged('reinventau', ['Argentina', 'Uruguay', 'masculine',
                                  'participle', 'past', 'singular']),
            tagged('reinvento', ['first-person', 'indicative', 'present', 'singular']),
            tagged('reinventas', ['indicative', 'informal', 'present',
                                  'second-person', 'singular']),
            tagged('reinventás', ['indicative', 'informal', 'present',
                                  'second-person', 'singular', 'vos-form']),
            tagged('reinventa', ['indicative', 'present', 'singular', 'third-person']),
            tagged('reinventamos', ['first-person', 'indicative', 'plural', 'present']),
            tagged('reinventáis', ['indicative', 'plural', 'present', 'second-person']),
            tagged('reinventan', ['indicative', 'plural', 'present', 'third-person']),
            tagged('reinventé', ['first-person', 'indicative', 'preterite', 'singular']),
            tagged('reinventara', ['first-person', 'imperfect', 'singular', 'subjunctive']),
            tagged('reinventase', ['first-person', 'imperfect', 'imperfect-se',
                                   'singular', 'subjunctive']),
            tagged('reinventa', ['imperative', 'informal', 'second-person', 'singular']),
            tagged('reinventá', ['imperative', 'informal', 'second-person',
                                 'singular', 'vos-form']),
            tagged('reinvente', ['formal', 'imperative', 'second-person-semantically',
                                 'singular', 'third-person']),
            tagged('reinventemos', ['first-person', 'imperative', 'plural']),
            tagged('reinventad', ['imperative', 'plural', 'second-person']),
            tagged('reinventen', ['formal', 'imperative', 'plural',
                                  'second-person-semantically', 'third-person']),
            tagged('reinvente', ['imperative', 'singular', 'third-person']),
            tagged('reinventes', ['imperative', 'negative', 'second-person', 'singular']),
            tagged('reinvente', ['formal', 'imperative', 'negative',
                                 'second-person-semantically', 'singular', 'third-person']),
            tagged('no reinvente', ['formal', 'imperative', 'negative',
                                    'second-person-semantically', 'singular', 'third-person']),
            tagged('reinventemos', ['first-person', 'imperative', 'negative', 'plural']),
            tagged('reinventéis', ['imperative', 'negative', 'plural', 'second-person']),
            tagged('reinventen', ['formal', 'imperative', 'negative', 'plural',
                                  'second-person-semantically', 'third-person']),
            tagged('reinventen', ['imperative', 'negative', 'plural', 'third-person']),
            tagged('reinventándolo', ['accusative', 'combined-form', 'gerund',
                                      'object-singular', 'object-third-person']),
            tagged('e-ie alternation', ['class']),
            tagged('reiventar', ['alternative'], None),
            tagged('no-table-tags', ['table-tags']),
            tagged('es-conj', ['inflection-template']),
            tagged('reinventarse', ['infinitive']),
            tagged('reinventándose', ['gerund']),
            tagged('me reinvento', ['first-person', 'indicative', 'present', 'singular']),
        ]
        autoenganarse = [
            tagged('no-table-tags', ['table-tags']),
            tagged('es-conj', ['inflection-template']),
            tagged('autoengañarse', ['infinitive']),
            tagged('autoengañándose', ['gerund']),
            tagged('autoengañado', ['masculine', 'participle', 'past', 'singular']),
            tagged('autoengañarme', ['first-person', 'infinitive', 'singular']),
            tagged('me autoengaño', ['first-person', 'indicative', 'present', 'singular']),
            tagged('te autoengañas', ['indicative', 'informal', 'present',
                                      'second-person', 'singular']),
            tagged('te autoengañás', ['indicative', 'informal', 'present',
                                      'second-person', 'singular', 'vos-form']),
            tagged('me autoengañé', ['first-person', 'indicative', 'preterite',
                                     'singular']),
            tagged('autoengáñate', ['imperative', 'informal', 'second-person',
                                    'singular']),
            tagged('te autoengañes', ['imperative', 'negative', 'second-person',
                                      'singular']),
            tagged('no te autoengañes', ['imperative', 'negative', 'second-person',
                                         'singular']),
        ]
        coayudar = [
            tagged('coayudo', ['first-person', 'present', 'singular'], None),
            tagged('coayudé', ['first-person', 'preterite', 'singular'], None),
            tagged('coayudado', ['participle', 'past'], None),
        ]
        entries = [
            {'word': 'hablar', 'pos': 'verb', 'forms': [tagged('hablo', [
                'first-person', 'indicative', 'present', 'singular'])], 'senses': []},
            {'word': 'reinventar', 'pos': 'verb', 'forms': reinventar, 'senses': []},
            {'word': 'autoengañarse', 'pos': 'verb', 'forms': autoenganarse,
             'senses': [{'tags': ['pronominal']}]},
            {'word': 'coayudar', 'pos': 'verb', 'forms': coayudar, 'senses': []},
            {'word': 'sinformas', 'pos': 'verb', 'forms': [], 'senses': []},
            {'word': 'sinformas', 'pos': 'noun', 'forms': [], 'senses': []},
        ]
        lines = [(json.dumps(entry, ensure_ascii=False) + '\n').encode('utf-8')
                 for entry in entries]
        archive = root / 'corpus/lexicon/sources/test-kaikki.jsonl.gz'
        archive.parent.mkdir(parents=True)
        with gzip.open(archive, 'wb') as stream:
            stream.writelines(lines)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        write(root / 'corpus/production/sources.json', {'sources': [{
            'id': wiki_forms.SOURCE_ID,
            'archive': {
                'bytes': archive.stat().st_size,
                'path': 'corpus/lexicon/sources/test-kaikki.jsonl.gz',
                'sha256': digest,
            },
        }]})
        return root, lines

    def test_gap_mapping_preserves_alternatives_constraints_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root, lines = self.fixture(directory)
            gaps = wiki_forms.read_gap_entries(root=root)
            self.assertEqual(['es:gap-1', 'es:gap-2', 'es:gap-3', 'es:gap-4'],
                             [entry['id'] for entry in gaps])

            document = wiki_forms.measure(root=root)
            coverage = document['coverage']
            self.assertEqual(4, coverage['gaps'])
            self.assertEqual(3, coverage['gapsWithExplicitForms'])
            self.assertEqual(3, coverage['mappedLemmas'])
            self.assertEqual(1, coverage['unavailableGaps'])
            self.assertEqual(1, coverage['pronominalLemmas'])
            self.assertGreater(coverage['constrainedForms'], 0)
            self.assertEqual({'es:gap-4'}, {item['entry_id']
                                             for item in document['unavailable']})

            records = {record['lemma']: record for record in document['records']}
            self.assertEqual({'reinventar', 'autoengañarse', 'coayudar'},
                             set(records))
            reinventar = records['reinventar']
            self.assertEqual(['reinventara', 'reinventase'],
                             reinventar['forms']['imperfect-subjunctive']['yo'])
            self.assertEqual(['reinvento'], reinventar['forms']['present']['yo'])
            self.assertFalse(any('me reinvento' in values
                                 for values in reinventar['forms']['present'].values()))
            self.assertEqual(['reinventa'], reinventar['forms']['affirmative-command']['tu'])
            self.assertEqual(['reinventá'], reinventar['forms']['affirmative-command']['vos'])
            self.assertEqual(['reinvente'],
                             reinventar['forms']['affirmative-command']['usted'])
            self.assertNotIn('el', reinventar['forms']['affirmative-command'])
            self.assertNotIn('ellos', reinventar['forms']['affirmative-command'])
            self.assertEqual(['no reinventes'],
                             reinventar['forms']['negative-command']['tu'])
            self.assertEqual(['no reinvente'],
                             reinventar['forms']['negative-command']['usted'])
            self.assertEqual(['no reinventemos'],
                             reinventar['forms']['negative-command']['nosotros'])
            self.assertEqual(['no reinventéis'],
                             reinventar['forms']['negative-command']['vosotros'])
            self.assertEqual(['no reinventen'],
                             reinventar['forms']['negative-command']['ustedes'])
            self.assertEqual(['reinventado', 'reinventau'], reinventar['forms']['participle'])
            self.assertFalse(any('reinventada' in values
                                 for values in reinventar['forms']['participle']))
            self.assertFalse(any('reinventándolo' in values
                                 for values in reinventar['forms'].get('gerund', [])))
            self.assertEqual(['reiventar'], reinventar['lemma_alternatives'])

            present_sources = reinventar['form_sources']['present']
            self.assertEqual(['informal'], present_sources['tu'][0]['constraints']['registers'])
            self.assertEqual(['vos-form'],
                             present_sources['vos'][0]['constraints']['regionalForms'])
            self.assertEqual(['formal'], reinventar['form_sources']
                             ['affirmative-command']['usted'][0]['constraints']['registers'])
            self.assertEqual(['Argentina', 'Uruguay'], reinventar['form_sources']
                             ['participle'][1]['constraints']['regions'])
            negative_sources = reinventar['form_sources']['negative-command']
            self.assertEqual('reinventes', negative_sources['tu'][0]['form'])
            self.assertEqual(1, len(negative_sources['usted']))
            self.assertTrue(negative_sources['tu'][0]['constraints']['negative'])
            self.assertEqual(2, negative_sources['tu'][0]['line'])
            self.assertEqual(hashlib.sha256(lines[1]).hexdigest(),
                             negative_sources['tu'][0]['lineSha256'])
            self.assertEqual(2, reinventar['provenance']['line'])
            self.assertEqual(hashlib.sha256(lines[1]).hexdigest(),
                             reinventar['provenance']['lineSha256'])
            self.assertEqual('reinventar', reinventar['provenance']['tableInfinitive'])
            self.assertEqual(1, reinventar['provenance']['tableBlock'])
            self.assertEqual(2, reinventar['provenance']['tableBlocks'])

            pronominal = records['autoengañarse']
            self.assertTrue(pronominal['pronominal'])
            self.assertEqual('autoengañar', pronominal['base_lemma'])
            self.assertEqual(['autoengañarse'], pronominal['forms']['infinitive'])
            self.assertEqual(['autoengañándose'], pronominal['forms']['gerund'])
            self.assertEqual(['me autoengaño'], pronominal['forms']['present']['yo'])
            self.assertTrue(pronominal['form_sources']['present']['yo'][0]
                            ['constraints']['pronominal'])
            self.assertEqual(['no te autoengañes'],
                             pronominal['forms']['negative-command']['tu'])
            negative_source = pronominal['form_sources']['negative-command']['tu'][0]
            self.assertEqual('te autoengañes', negative_source['form'])
            self.assertTrue(negative_source['constraints']['pronominal'])
            self.assertTrue(negative_source['constraints']['negative'])

            coayudar = records['coayudar']
            self.assertNotIn('present', coayudar['forms'])
            self.assertEqual(['coayudé'], coayudar['forms']['preterite']['yo'])
            self.assertEqual(['coayudado'], coayudar['forms']['participle'])
            self.assertEqual(1, coayudar['skipped']['ambiguous mood'])

    def test_cross_verb_slash_participle_alternatives_are_rejected(self):
        for lemma, form in (
                ('sobrescribir', 'sobresuscrito/suscripto'),
                ('coscribir', 'cosuscrito/suscripto')):
            with self.subTest(form=form):
                entry = {
                    'word': lemma,
                    'pos': 'verb',
                    'forms': [
                        tagged(lemma, ['infinitive']),
                        tagged(form, ['Argentina', 'Uruguay', 'participle', 'past']),
                    ],
                    'senses': [],
                }

                record = wiki_forms.map_entry(
                    entry, line=3, line_sha256='b' * 64, source_version='test')

                self.assertEqual([lemma], record['forms']['infinitive'])
                self.assertNotIn('participle', record['forms'])
                self.assertEqual({'ambiguous slash alternatives': 1},
                                 record['skipped'])

    def test_slash_participle_alternatives_with_accents_are_rejected(self):
        entry = {
            'word': 'freír',
            'pos': 'verb',
            'forms': [
                tagged('freír', ['infinitive']),
                tagged('frito/freído', ['participle', 'past']),
            ],
            'senses': [],
        }

        record = wiki_forms.map_entry(
            entry, line=1, line_sha256='c' * 64, source_version='test')

        self.assertNotIn('participle', record['forms'])
        self.assertEqual(1, record['skipped']['ambiguous slash alternatives'])

    def test_ambiguous_slash_participle_alternatives_are_excluded(self):
        entry = {
            'word': 'sobrescribir',
            'pos': 'verb',
            'forms': [
                tagged('sobrescribir', ['infinitive']),
                tagged('sobrescrito/a', ['participle', 'past']),
                tagged('sobresuscrito/', ['participle', 'past']),
                tagged('/suscripto', ['participle', 'past']),
                tagged('sobresuscrito//suscripto', ['participle', 'past']),
            ],
            'senses': [],
        }

        record = wiki_forms.map_entry(
            entry, line=1, line_sha256='d' * 64, source_version='test')

        self.assertNotIn('participle', record['forms'])
        self.assertEqual(4, record['skipped']['ambiguous slash alternatives'])

    def test_duplicate_slash_participle_alternatives_are_rejected(self):
        entry = {
            'word': 'suscripto',
            'pos': 'verb',
            'forms': [
                tagged('suscripto', ['infinitive']),
                tagged('suscripto/suscripto', ['participle', 'past']),
            ],
            'senses': [],
        }

        record = wiki_forms.map_entry(
            entry, line=1, line_sha256='e' * 64, source_version='test')

        self.assertNotIn('participle', record['forms'])
        self.assertEqual(1, record['skipped']['ambiguous slash alternatives'])

    def test_pinned_archive_must_match_declared_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root, _ = self.fixture(directory)
            archive = root / 'corpus/lexicon/sources/test-kaikki.jsonl.gz'
            with gzip.open(archive, 'ab') as stream:
                stream.write(b' ')
            with self.assertRaisesRegex(ValueError, 'archive changed'):
                wiki_forms.measure(root=root)

    def test_missing_archive_fails_before_measurement(self):
        with tempfile.TemporaryDirectory() as directory:
            root, _ = self.fixture(directory)
            (root / 'corpus/lexicon/sources/test-kaikki.jsonl.gz').unlink()
            with self.assertRaises(wiki_forms.MissingSourceArchive):
                wiki_forms.measure(root=root)

    @unittest.skipUnless(ARCHIVE.is_file(), 'pinned Kaikki archive is not present')
    def test_pinned_archive_measures_670_gap_lemmas(self):
        document = wiki_forms.measure(root=ROOT)
        coverage = document['coverage']
        self.assertEqual(3188, coverage['gaps'])
        self.assertEqual(670, coverage['gapsWithExplicitForms'])
        self.assertEqual(670, coverage['mappedLemmas'])
        self.assertEqual(2518, coverage['unavailableGaps'])
        self.assertEqual(670, len(document['records']))
        self.assertEqual('b25cd18584e510c516e4c9afac42a87e5acfd6bc1a13ea96a94057899521a427',
                         document['source']['version'])


if __name__ == '__main__':
    unittest.main()
