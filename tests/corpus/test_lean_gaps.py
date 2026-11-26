"""Inference and reference-coverage tests for lean corpus gaps."""
from contextlib import redirect_stdout
import gzip
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tooling.corpus.common import fingerprint, read, write
from tooling.production import lean, lean_gaps


ROOT = Path(__file__).resolve().parents[2]
RULES = read(ROOT / 'corpus/production/rules.json')
REQUIREMENTS = read(ROOT / 'corpus/requirements.json')
TEMPLATES = read(ROOT / 'corpus/production/templates.json')


def entry(identity, lemma):
    return {'id': identity, 'lemma': lemma, 'count': 1, 'line': 1}


def source_record(identity, lemma, forms):
    return {
        'entry_id': identity, 'lemma': lemma, 'version': 'test-source',
        'forms': forms,
        'provenance': {'kind': 'source_attested', 'source_id': 'test-source'},
    }


def write_archive(root, entries):
    archive_path = Path(root) / 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz'
    archive_path.parent.mkdir(parents=True)
    lines = []
    with gzip.open(archive_path, 'wt', encoding='utf-8') as stream:
        for item in entries:
            line = json.dumps(item) + '\n'
            stream.write(line)
            lines.append(line.encode('utf-8'))
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    write(Path(root) / 'corpus/production/sources.json', {'sources': [{
        'id': 'kaikki-Spanish-local',
        'archive': {
            'path': 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz',
            'sha256': digest,
        },
    }]})
    return digest, lines


class LeanGapGenerationTests(unittest.TestCase):
    def test_explicitly_suppressed_lemma_keeps_identity_without_generated_forms(self):
        record = {
            'entry_id': 'es:entry-00638', 'lemma': 'anser',
            'forms': {},
            'forms_suppressed': {'reason': 'Not supported as a Spanish verb.',
                                 'sources': ['https://example.test/source']},
            'version': lean.GAP_FORMS_VERSION,
            'provenance': {'kind': 'regular_fallback_inference', 'inference': True},
        }

        candidate = lean._candidate(
            record, REQUIREMENTS, RULES, TEMPLATES, complete=False,
            require_gloss=False, allow_missing_gloss=True)

        self.assertEqual('es:entry-00638', candidate['detail']['entryId'])
        self.assertEqual([], candidate['detail']['cells'])
        self.assertEqual({}, candidate['contents'][0]['cells'])

    def test_prefix_inference_composes_a_known_base_without_claiming_source(self):
        base = source_record('es:synthetic-inventar', 'inventar', {
            'present': {'yo': ['invento'], 'tu': ['inventas'], 'el': ['inventa']},
            'preterite': {'yo': ['inventé']},
            'infinitive': ['inventar'], 'gerund': ['inventando'],
            'participle': ['inventado'],
        })
        record = lean_gaps.generate_record(
            entry('es:entry-08477', 'reinventar'), {}, {'inventar': base}, RULES)

        self.assertEqual(lean_gaps.VERSION, record['version'])
        self.assertEqual('prefix_inference', record['provenance']['kind'])
        self.assertIs(True, record['provenance']['inference'])
        self.assertEqual('re', record['provenance']['prefix'])
        self.assertEqual('inventar', record['provenance']['base_lemma'])
        self.assertEqual(base['entry_id'], record['provenance']['base_entry_id'])
        self.assertEqual(fingerprint(base['forms']),
                         record['provenance']['base_forms_sha256'])
        self.assertEqual(['reinvento'], record['forms']['present']['yo'])
        self.assertEqual(['reinventé'], record['forms']['preterite']['yo'])
        self.assertEqual(['reinventar'], record['forms']['infinitive'])
        self.assertEqual(['reinventando'], record['forms']['gerund'])
        self.assertEqual(['reinventado'], record['forms']['participle'])
        self.assertEqual('inventar', record['base_lemma'])
        self.assertFalse(record['provenance']['kind'].startswith('source_attested'))

    def test_prefix_inference_preserves_pronominal_clitics(self):
        base = source_record('es:synthetic-enganar', 'engañarse', {
            'present': {'yo': ['me engaño'], 'tu': ['te engañas'],
                        'el': ['se engaña']},
            'infinitive': ['engañarse'], 'gerund': ['engañándose'],
            'participle': ['engañado'],
        })
        record = lean_gaps.generate_record(
            entry('es:synthetic-autoenganarse', 'autoengañarse'), {},
            {'engañarse': base}, RULES)

        self.assertEqual('prefix_inference', record['provenance']['kind'])
        self.assertTrue(record['pronominal'])
        self.assertEqual(['me autoengaño'], record['forms']['present']['yo'])
        self.assertEqual(['autoengañarse'], record['forms']['infinitive'])
        self.assertEqual(['autoengañándose'], record['forms']['gerund'])

    def test_prefix_inference_excludes_ambiguous_slash_base_forms(self):
        cases = {'sobresuscribir': 'sobre', 'cosuscribir': 'co'}
        base = source_record('es:synthetic-suscribir', 'suscribir', {
            'present': {'yo': ['suscribo']}, 'infinitive': ['suscribir'],
            'gerund': ['suscribiendo'], 'participle': ['suscrito/suscripto'],
            'present-perfect': {'yo': ['he suscrito']},
            'compound-infinitive': ['haber suscrito/suscripto'],
            'compound-gerund': ['habiendo suscrito/suscripto'],
        })

        for lemma, prefix in cases.items():
            with self.subTest(lemma=lemma):
                record = lean_gaps.generate_record(
                    entry(f'es:synthetic-{lemma}', lemma), {},
                    {'suscribir': base}, RULES)
                forms = record['forms']

                self.assertEqual('prefix_inference', record['provenance']['kind'])
                self.assertEqual([prefix + 'suscribo'], forms['present']['yo'])
                self.assertEqual(['he ' + prefix + 'suscrito'],
                                 forms['present-perfect']['yo'])
                self.assertNotIn('participle', forms)
                self.assertNotIn('compound-infinitive', forms)
                self.assertNotIn('compound-gerund', forms)
                values = []
                for value in forms.values():
                    if isinstance(value, dict):
                        values.extend(form for alternatives in value.values()
                                      for form in alternatives)
                    else:
                        values.extend(value)
                self.assertFalse(any('/' in form for form in values))

    def test_prefix_inference_retains_clean_base_alternatives(self):
        cases = {'sobresuscribir': 'sobre', 'cosuscribir': 'co'}
        base = source_record('es:synthetic-suscribir', 'suscribir', {
            'infinitive': ['suscribir'], 'gerund': ['suscribiendo'],
            'participle': ['suscrito/suscripto', 'suscrito'],
            'compound-infinitive': ['haber suscrito/suscripto', 'haber suscrito'],
            'compound-gerund': ['habiendo suscrito/suscripto',
                                'habiendo suscrito'],
        })

        for lemma, prefix in cases.items():
            with self.subTest(lemma=lemma):
                record = lean_gaps.generate_record(
                    entry(f'es:synthetic-{lemma}', lemma), {},
                    {'suscribir': base}, RULES)

                self.assertEqual([prefix + 'suscrito'],
                                 record['forms']['participle'])
                self.assertEqual(['haber ' + prefix + 'suscrito'],
                                 record['forms']['compound-infinitive'])
                self.assertEqual(['habiendo ' + prefix + 'suscrito'],
                                 record['forms']['compound-gerund'])

    def test_irregular_family_inference_replaces_the_model_prefix(self):
        model = source_record('es:synthetic-conducir', 'conducir', {
            'present': {'yo': ['conduzco'], 'tu': ['conduces'], 'el': ['conduce']},
            'preterite': {'yo': ['conduje']},
            'infinitive': ['conducir'], 'gerund': ['conduciendo'],
            'participle': ['conducido'],
        })
        record = lean_gaps.generate_record(
            entry('es:synthetic-producir', 'producir'), {},
            {'conducir': model}, RULES)

        self.assertEqual('irregular_family_inference', record['provenance']['kind'])
        self.assertIs(True, record['provenance']['inference'])
        self.assertEqual('ducir', record['provenance']['family_suffix'])
        self.assertEqual('conducir', record['provenance']['family_model'])
        self.assertEqual('prefix', record['provenance']['family_mode'])
        self.assertEqual('con', record['provenance']['model_replaced'])
        self.assertEqual('pro', record['provenance']['model_replacement'])
        self.assertEqual(model['entry_id'], record['provenance']['model_entry_id'])
        self.assertEqual(fingerprint(model['forms']),
                         record['provenance']['model_forms_sha256'])
        self.assertEqual(['produzco'], record['forms']['present']['yo'])
        self.assertEqual(['produje'], record['forms']['preterite']['yo'])
        self.assertEqual(['producir'], record['forms']['infinitive'])

    def test_irregular_family_inference_replaces_an_irregular_stem(self):
        model = source_record('es:synthetic-construir', 'construir', {
            'present': {'yo': ['construyo'], 'tu': ['construyes']},
            'preterite': {'yo': ['construí'], 'el': ['construyó']},
            'infinitive': ['construir'], 'gerund': ['construyendo'],
            'participle': ['construido'],
        })
        record = lean_gaps.generate_record(
            entry('es:synthetic-sustituir', 'sustituir'), {},
            {'construir': model}, RULES)

        self.assertEqual('irregular_family_inference', record['provenance']['kind'])
        self.assertEqual('uir', record['provenance']['family_suffix'])
        self.assertEqual('stem', record['provenance']['family_mode'])
        self.assertEqual('constru', record['provenance']['model_replaced'])
        self.assertEqual('sustitu', record['provenance']['model_replacement'])
        self.assertEqual(['sustituyo'], record['forms']['present']['yo'])
        self.assertEqual(['sustituí'], record['forms']['preterite']['yo'])

    def test_prefix_inference_takes_precedence_over_family_and_regular(self):
        base = source_record('es:synthetic-conducir', 'conducir', {
            'present': {'yo': ['conduzco']}, 'infinitive': ['conducir'],
        })
        record = lean_gaps.generate_record(
            entry('es:synthetic-reconducir', 'reconducir'), {},
            {'conducir': base}, RULES)
        self.assertEqual('prefix_inference', record['provenance']['kind'])
        self.assertEqual('re', record['provenance']['prefix'])

    def test_regular_fallback_applies_orthographic_stem_changes(self):
        cases = {
            'buscar': ('busco', 'busqué', 'busque'),
            'llegar': ('llego', 'llegué', 'llegue'),
            'cruzar': ('cruzo', 'crucé', 'cruce'),
            'coger': ('cojo', 'cogí', 'coja'),
            'vencer': ('venzo', 'vencí', 'venza'),
            'distinguir': ('distingo', 'distinguí', 'distinga'),
        }
        for lemma, (present, preterite, subjunctive) in cases.items():
            with self.subTest(lemma=lemma):
                forms = lean_gaps._regular_forms(lemma, RULES)
                self.assertEqual([present], forms['present']['yo'])
                self.assertEqual([preterite], forms['preterite']['yo'])
                self.assertEqual([subjunctive], forms['present-subjunctive']['yo'])
                self.assertEqual([lemma], forms['infinitive'])

    def test_regular_fallback_attaches_pronominal_clitics(self):
        forms = lean_gaps._regular_forms('autoengañarse', RULES)
        self.assertEqual(['me autoengaño'], forms['present']['yo'])
        self.assertEqual(['te autoengañas'], forms['present']['tu'])
        self.assertEqual(['autoengáñate'], forms['affirmative-command']['tu'])
        self.assertEqual(['autoengañémonos'], forms['affirmative-command']['nosotros'])
        self.assertEqual(['autoengañaos'], forms['affirmative-command']['vosotros'])
        self.assertEqual(['no te autoengañes'], forms['negative-command']['tu'])
        self.assertEqual(['no nos autoengañemos'], forms['negative-command']['nosotros'])
        self.assertEqual(['autoengañarse'], forms['infinitive'])
        self.assertEqual(['autoengañándose'], forms['gerund'])
        self.assertEqual(['autoengañado'], forms['participle'])
        self.assertEqual(['habiéndose autoengañado'], forms['compound-gerund'])

    def test_regular_fallback_records_the_rules_identity(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-hablar', 'hablar'), {}, {}, RULES)
        provenance = record['provenance']
        self.assertEqual('regular_fallback_inference', provenance['kind'])
        self.assertIs(True, provenance['inference'])
        self.assertEqual('production-rules', provenance['source_id'])
        self.assertEqual(RULES['version'], provenance['rules_version'])
        self.assertEqual(fingerprint(RULES), provenance['rules_sha256'])
        self.assertEqual(['hablo'], record['forms']['present']['yo'])

    def test_explicit_subjunctive_override_keeps_negative_commands_consistent(self):
        cases = {
            'hablar': ('hablés', 'no hablés'),
            'autoengañarse': ('te engañés', 'no te engañés'),
        }
        for lemma, (subjunctive, negative) in cases.items():
            with self.subTest(lemma=lemma):
                record = lean_gaps.generate_record(
                    entry(f'es:synthetic-{lemma}', lemma), {}, {}, RULES)
                updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
                    'forms': {'present-subjunctive': {'tu': [subjunctive]}},
                }})

                self.assertEqual([subjunctive],
                                 updated['forms']['present-subjunctive']['tu'])
                self.assertEqual([subjunctive],
                                 updated['forms']['present-subjunctive']['vos'])
                self.assertEqual([negative], updated['forms']['negative-command']['tu'])
                self.assertEqual([negative], updated['forms']['negative-command']['vos'])
                self.assertEqual([
                    {'category': 'present-subjunctive', 'subject': 'vos',
                     'from': {'category': 'present-subjunctive', 'subject': 'tu'}},
                    {'category': 'negative-command', 'subject': 'tu',
                     'from': {'category': 'present-subjunctive', 'subject': 'tu'}},
                    {'category': 'negative-command', 'subject': 'vos',
                     'from': {'category': 'present-subjunctive', 'subject': 'vos'}},
                ], updated['provenance']['explicit_forms']['derived'])

        record = lean_gaps.generate_record(
            entry('es:synthetic-hablar-explicit-negative', 'hablar'), {}, {}, RULES)
        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {
                'present-subjunctive': {'tu': ['hablés']},
                'negative-command': {'tu': ['no hables']},
            },
        }})
        self.assertEqual(['no hables'], updated['forms']['negative-command']['tu'])
        self.assertEqual(['no hablés'], updated['forms']['negative-command']['vos'])
        self.assertEqual([
            {'category': 'present-subjunctive', 'subject': 'vos',
             'from': {'category': 'present-subjunctive', 'subject': 'tu'}},
            {'category': 'negative-command', 'subject': 'vos',
             'from': {'category': 'present-subjunctive', 'subject': 'vos'}},
        ], updated['provenance']['explicit_forms']['derived'])

    def test_explicit_vos_and_negative_commands_are_not_replaced_by_tu(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-hablar-explicit-vos', 'hablar'), {}, {}, RULES)
        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {
                'present-subjunctive': {'tu': ['hables'], 'vos': ['hablés']},
                'negative-command': {'vos': ['no hables-explicit']},
            },
        }})

        self.assertEqual(['hablés'], updated['forms']['present-subjunctive']['vos'])
        self.assertEqual(['no hables-explicit'],
                         updated['forms']['negative-command']['vos'])
        self.assertEqual(['no hables'], updated['forms']['negative-command']['tu'])
        self.assertEqual([{
            'category': 'negative-command', 'subject': 'tu',
            'from': {'category': 'present-subjunctive', 'subject': 'tu'},
        }], updated['provenance']['explicit_forms']['derived'])

    def test_explicit_nonfinite_override_refreshes_principal_parts(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-hablar-nonfinite', 'hablar'), {}, {}, RULES)
        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {
                'gerund': ['hablando-explicit'],
                'participle': ['hablado-explicit'],
            },
        }})

        self.assertEqual(['hablando-explicit'], updated['forms']['gerund'])
        self.assertEqual(['hablado-explicit'], updated['forms']['participle'])
        self.assertEqual({
            'gerund': 'hablando-explicit',
            'participle': 'hablado-explicit',
        }, updated['principal_parts'])

    def test_explicit_participle_override_refreshes_every_compound_form(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-trascribir', 'trascribir'), {}, {}, RULES)
        self.assertEqual(['trascribido'], record['forms']['participle'])

        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {'participle': ['trascrito']},
            'form_sources': {},
        }})

        self.assertEqual(['trascrito'], updated['forms']['participle'])
        self.assertEqual(['he trascrito'], updated['forms']['present-perfect']['yo'])
        self.assertEqual(['haber trascrito'], updated['forms']['compound-infinitive'])
        self.assertEqual(['habiendo trascrito'], updated['forms']['compound-gerund'])
        self.assertEqual('trascrito', updated['principal_parts']['participle'])
        for category in lean_gaps.COMPOUND:
            for subject, alternatives in updated['forms'][category].items():
                with self.subTest(category=category, subject=subject):
                    self.assertTrue(all(form.endswith(' trascrito')
                                        for form in alternatives))
                    self.assertFalse(any('trascribido' in form
                                         for form in alternatives))

    def test_explicit_participle_override_combines_every_alternative(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-sobrescribir', 'sobrescribir'), {}, {}, RULES)
        participles = ['sobresuscrito', 'suscripto']

        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {'participle': participles},
            'form_sources': {},
        }})

        self.assertEqual(participles, updated['forms']['participle'])
        self.assertEqual(['he sobresuscrito', 'he suscripto'],
                         updated['forms']['present-perfect']['yo'])
        self.assertEqual(['haber sobresuscrito', 'haber suscripto'],
                         updated['forms']['compound-infinitive'])
        self.assertEqual(['habiendo sobresuscrito', 'habiendo suscripto'],
                         updated['forms']['compound-gerund'])
        for category in lean_gaps.COMPOUND:
            for subject, alternatives in updated['forms'][category].items():
                with self.subTest(category=category, subject=subject):
                    self.assertTrue(all(any(form.endswith(' ' + participle)
                                            for participle in participles)
                                        for form in alternatives))

    def test_pronominal_participle_override_keeps_clitics_with_compounds(self):
        record = lean_gaps.generate_record(
            entry('es:synthetic-sobrescribirse', 'sobrescribirse'), {}, {}, RULES)

        updated = lean_gaps._apply_explicit_forms(record, {'explicit': {
            'forms': {'participle': ['sobresuscrito', 'suscripto']},
            'form_sources': {},
        }})

        self.assertEqual(['me he sobresuscrito', 'me he suscripto'],
                         updated['forms']['present-perfect']['yo'])
        self.assertEqual(['me había sobresuscrito', 'me había suscripto'],
                         updated['forms']['pluperfect']['yo'])
        self.assertEqual(['haberse sobresuscrito', 'haberse suscripto'],
                         updated['forms']['compound-infinitive'])
        self.assertEqual(['habiéndose sobresuscrito', 'habiéndose suscripto'],
                         updated['forms']['compound-gerund'])

    def test_empty_family_prefix_reaches_compound_participle(self):
        cases = {
            'macrooler': ('oler', 'olido', 'macroolido', 'he macroolido'),
            'correír': ('reír', 'reído', 'correído', 'he correído'),
            'impoder': ('poder', 'podido', 'impodido', 'he impodido'),
        }
        for lemma, (model_lemma, model_participle, participle, perfect) in cases.items():
            with self.subTest(lemma=lemma):
                model = source_record(f'es:synthetic-{model_lemma}', model_lemma, {
                    'present': {'yo': ['modelo']},
                    'infinitive': [model_lemma],
                    'gerund': ['modelando'],
                    'participle': [model_participle],
                    'present-perfect': {'yo': ['he ' + model_participle]},
                    'compound-infinitive': ['haber ' + model_participle],
                    'compound-gerund': ['habiendo ' + model_participle],
                })
                record = lean_gaps.generate_record(
                    entry(f'es:synthetic-{lemma}', lemma), {},
                    {model_lemma: model}, RULES)

                self.assertEqual('irregular_family_inference',
                                 record['provenance']['kind'])
                self.assertEqual([participle], record['forms']['participle'])
                self.assertEqual([perfect], record['forms']['present-perfect']['yo'])
                self.assertEqual(['haber ' + participle],
                                 record['forms']['compound-infinitive'])
                self.assertEqual(['habiendo ' + participle],
                                 record['forms']['compound-gerund'])
                self.assertFalse(any('macrohe' in form or 'corhe' in form or
                                     'imhe' in form
                                     for forms in record['forms'].values()
                                     if isinstance(forms, dict)
                                     for alternatives in forms.values()
                                     for form in alternatives))

    def test_empty_family_prefix_preserves_pronominal_compound_structure(self):
        self.assertEqual('me he correído',
                         lean_gaps._replace_core('me he reído', '', 'cor'))
        self.assertEqual('no me he correído',
                         lean_gaps._replace_core('no me he reído', '', 'cor'))
        self.assertEqual('haber correído',
                         lean_gaps._replace_core('haber reído', '', 'cor'))


class LeanGapReferenceTests(unittest.TestCase):
    def test_reference_parser_rejects_combined_and_object_forms(self):
        self.assertEqual(('present', 'yo'), lean_gaps._reference_form({
            'form': 'hablo',
            'tags': ['indicative', 'present', 'first-person', 'singular']}))
        self.assertEqual(('present-subjunctive', 'vos'), lean_gaps._reference_form({
            'form': 'hables',
            'tags': ['subjunctive', 'present', 'second-person', 'singular', 'vos-form']}))
        self.assertEqual(('conditional', 'yo'), lean_gaps._reference_form({
            'form': 'hablaría',
            'tags': ['indicative', 'conditional', 'first-person', 'singular']}))
        self.assertEqual(('affirmative-command', 'vosotros'), lean_gaps._reference_form({
            'form': 'hablad', 'tags': ['imperative', 'second-person', 'plural']}))
        self.assertEqual(('negative-command', 'usted'), lean_gaps._reference_form({
            'form': 'no hable', 'tags': ['imperative', 'negative', 'formal', 'singular']}))
        self.assertEqual(('participle', None), lean_gaps._reference_form({
            'form': 'hablado', 'tags': ['participle', 'past']}))
        self.assertIsNone(lean_gaps._reference_form({
            'form': 'se lo habló', 'tags': ['combined-form', 'object-third-person',
                                            'indicative', 'preterite']}))
        self.assertIsNone(lean_gaps._reference_form({
            'form': 'lo hablo', 'tags': ['object-third-person', 'indicative', 'present']}))
        self.assertIsNone(lean_gaps._reference_form({
            'form': 'hablado', 'tags': ['participle', 'past', 'masculine']}))
        self.assertIsNone(lean_gaps._reference_form({
            'form': 'hablar', 'tags': ['table-tags']}))

    def test_reference_projection_preserves_explicit_vos_and_negative_commands(self):
        projected = lean_gaps._project_reference({
            'present-subjunctive': {'tu': ['hables'], 'vos': ['hablés']},
            'negative-command': {'tu': ['no hables-explicit']},
        })

        self.assertEqual({'hablés'}, projected['present-subjunctive']['vos'])
        self.assertEqual({'no hables-explicit'}, projected['negative-command']['tu'])
        self.assertEqual({'no hablés'}, projected['negative-command']['vos'])

        missing_vos = lean_gaps._project_reference({
            'present-subjunctive': {'tu': ['hables']},
        })
        self.assertEqual({'hables'}, missing_vos['present-subjunctive']['vos'])
        self.assertEqual({'no hables'}, missing_vos['negative-command']['tu'])
        self.assertEqual({'no hables'}, missing_vos['negative-command']['vos'])

    def test_reference_reader_uses_the_pinned_archive_without_attesting_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path = root / 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz'
            archive_path.parent.mkdir(parents=True)
            entries = [
                {'word': 'comisariar', 'pos': 'verb', 'forms': [
                    {'form': 'comisariar', 'tags': ['infinitive']},
                    {'form': 'comisario',
                     'tags': ['indicative', 'present', 'first-person', 'singular']},
                    {'form': 'comisarío',
                     'tags': ['indicative', 'present', 'first-person', 'singular']},
                    {'form': 'lo comisario',
                     'tags': ['combined-form', 'indicative', 'present']},
                ]},
                {'word': 'festinar', 'pos': 'verb', 'forms': [
                    {'form': 'festino',
                     'tags': ['indicative', 'present', 'first-person', 'singular']},
                ]},
            ]
            with gzip.open(archive_path, 'wt', encoding='utf-8') as stream:
                for item in entries:
                    stream.write(json.dumps(item) + '\n')
            digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
            write(root / 'corpus/production/sources.json', {'sources': [{
                'id': 'kaikki-Spanish-local',
                'archive': {
                    'path': 'corpus/lexicon/sources/kaikki-Spanish.jsonl.gz',
                    'sha256': digest,
                },
            }]})

            reference, provenance = lean_gaps.read_reference_forms(
                {'comisariar', 'festinar', 'absentir'}, root=root)

            self.assertEqual({'comisariar', 'festinar'}, set(reference))
            present = reference['comisariar']['forms']['present']['yo']
            self.assertIn('comisario', present)
            self.assertIn('comisarío', present)
            self.assertNotIn('lo comisario', present)
            self.assertEqual('verb_head', reference['comisariar']['kind'])
            self.assertEqual(digest, provenance['source_version'])
            self.assertEqual('kaikki-Spanish-local', provenance['source_id'])

    def test_reference_reader_uses_explicit_wiktionary_cells_with_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            digest, lines = write_archive(root, [
                {'word': 'comisariar', 'pos': 'verb', 'forms': [
                    {'form': 'comisariar', 'tags': ['infinitive']},
                    {'form': 'comisarío',
                     'tags': ['indicative', 'present', 'first-person', 'singular']},
                ]},
                {'word': 'transcender', 'pos': 'verb', 'forms': [
                    {'form': 'transcender', 'tags': ['infinitive']},
                    {'form': 'transciendo',
                     'tags': ['indicative', 'present', 'first-person', 'singular']},
                    {'form': 'transciendes',
                     'tags': ['indicative', 'present', 'second-person', 'singular']},
                ]},
            ])

            reference, _ = lean_gaps.read_reference_forms(
                {'comisariar', 'transcender'}, root=root)

            self.assertEqual(['comisarío'],
                             reference['comisariar']['forms']['present']['yo'])
            self.assertEqual(['transciendo'],
                             reference['transcender']['forms']['present']['yo'])
            explicit = reference['transcender']['explicit']
            self.assertEqual(digest, explicit['provenance']['source_version'])
            self.assertEqual({'line': 2,
                              'lineSha256': hashlib.sha256(lines[1]).hexdigest(),
                              'kind': 'wiktionary_explicit_forms'},
                             explicit['provenance']['entries'][0])
            self.assertEqual(hashlib.sha256(lines[1]).hexdigest(),
                             explicit['form_sources']['present']['yo'][0]['lineSha256'])

    def test_reference_reader_indexes_inflected_entries_by_form_of_lemma(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            digest, lines = write_archive(root, [
                {'word': 'comisarío', 'pos': 'verb', 'senses': [{
                    'form_of': [{'word': 'comisariar'}],
                    'tags': ['indicative', 'present', 'first-person', 'singular'],
                }]},
            ])

            reference, _ = lean_gaps.read_reference_forms({'comisariar'}, root=root)

            reference_entry = reference['comisariar']
            self.assertEqual('inflected_entries', reference_entry['kind'])
            self.assertEqual(['comisarío'], reference_entry['forms']['present']['yo'])
            self.assertEqual([1], reference_entry['lines'])
            self.assertEqual(digest,
                             reference_entry['explicit']['provenance']['source_version'])
            self.assertEqual(hashlib.sha256(lines[0]).hexdigest(),
                             reference_entry['explicit']['form_sources']['present']['yo'][0]['lineSha256'])

            record = lean_gaps.generate_record(
                entry('es:entry-comisariar', 'comisariar'), {}, {}, RULES)
            overlaid = lean_gaps._apply_explicit_forms(record, reference_entry)
            source = overlaid['form_sources']['present']['yo'][0]
            self.assertEqual(['comisarío'], overlaid['forms']['present']['yo'])
            self.assertEqual('comisarío', source['form'])
            self.assertEqual(1, source['line'])
            self.assertEqual(hashlib.sha256(lines[0]).hexdigest(), source['lineSha256'])

    def test_coverage_accepts_generated_subsets_and_reports_disagreements(self):
        record = {
            'entry_id': 'es:hablar', 'lemma': 'hablar',
            'provenance': {'kind': 'regular_fallback_inference'},
            'forms': {'present': {'yo': ['hablo'], 'tu': ['hablas']},
                      'infinitive': ['hablar']},
        }
        supported = lean_gaps._reference_coverage([record], {'hablar': {
            'kind': 'verb_head',
            'forms': {'present': {'yo': ['hablo', 'hablo?'], 'tu': ['hablas']},
                      'infinitive': ['hablar']},
        }})
        self.assertEqual(3, supported['cells'])
        self.assertEqual(3, supported['supportedCells'])
        self.assertEqual(1.0, supported['supportedCellRate'])
        self.assertEqual(1, supported['supportedEntries'])

        unsupported = lean_gaps._reference_coverage([record], {'hablar': {
            'kind': 'verb_head',
            'forms': {'present': {'yo': ['habla']}},
        }})
        self.assertEqual(1, unsupported['cells'])
        self.assertEqual(0, unsupported['supportedCells'])
        self.assertEqual(0.0, unsupported['supportedCellRate'])
        self.assertEqual(['hablo'], unsupported['unsupportedExamples'][0]['generated'])

        missing = lean_gaps._reference_coverage([record], {'hablar': {
            'kind': 'verb_head',
            'forms': {'present': {'yo': ['hablo'], 'tu': ['hablas'],
                                  'el': ['habla']}},
        }})
        self.assertEqual(3, missing['cells'])
        self.assertEqual(2, missing['supportedCells'])
        self.assertEqual(1, missing['unsupportedCells'])
        self.assertAlmostEqual(2 / 3, missing['supportedCellRate'])
        self.assertEqual({
            'entryId': 'es:hablar', 'lemma': 'hablar',
            'method': 'regular_fallback_inference', 'category': 'present',
            'subject': 'el', 'expected': ['habla'], 'generated': [],
        }, missing['unsupportedExamples'][0])


class LeanGapBuildTests(unittest.TestCase):
    def root(self, root):
        rules = RULES
        write(root / 'corpus/production/rules.json', rules)
        write(root / 'corpus/production/lexicon.json', {'records': []})
        write(root / 'corpus/inventory.json', {'entries': [
            entry('es:entry-hablar', 'hablar'),
        ]})
        write(root / 'corpus/production/matches.json', {'entries': [{
            **entry('es:entry-hablar', 'hablar'), 'status': 'source-gap',
        }]})
        return read(root / 'corpus/inventory.json'), read(root / 'corpus/production/matches.json')

    def test_build_writes_records_with_measured_reference_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, matches = self.root(root)
            generated = lean_gaps.generate_record(
                inventory['entries'][0], {}, {}, RULES)
            reference = {'hablar': {'kind': 'verb_head', 'forms': generated['forms']}}
            output = root / 'corpus/lean/gap-forms.json'

            document = lean_gaps.build_gap_forms(root=root, path=output, reference=reference)

            self.assertEqual(1, len(document['records']))
            self.assertEqual([], document['unavailable'])
            self.assertEqual({'regular_fallback_inference': 1}, document['methodCounts'])
            self.assertEqual(fingerprint(inventory), document['inventoryHash'])
            self.assertEqual(fingerprint(matches), document['sourceMatchesHash'])
            self.assertEqual(fingerprint(RULES), document['rulesHash'])
            self.assertEqual(1, document['reference']['entries'])
            self.assertEqual(1.0,
                             document['reference']['coverage']['supportedCellRate'])
            self.assertEqual(1.0,
                             document['reference']['sourceConsistency']['supportedCellRate'])
            self.assertEqual(document, read(output))
            self.assertEqual(document, lean.gap_forms_manifest(output))

    def test_build_fails_closed_below_the_reference_gate_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.root(root)
            output = root / 'corpus/lean/gap-forms.json'
            reference = {'hablar': {
                'kind': 'verb_head', 'forms': {'present': {'yo': ['habla']}},
            }}
            with self.assertRaisesRegex(ValueError, 'fall below archive reference coverage'):
                lean_gaps.build_gap_forms(root=root, path=output, reference=reference)
            self.assertFalse(output.exists())

    def test_build_default_output_is_under_the_requested_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, _ = self.root(root)
            generated = lean_gaps.generate_record(
                inventory['entries'][0], {}, {}, RULES)
            reference = {'hablar': {'kind': 'verb_head', 'forms': generated['forms']}}

            lean_gaps.build_gap_forms(root=root, reference=reference)

            self.assertTrue((root / 'corpus/lean/gap-forms.json').is_file())

    def test_build_uses_explicit_forms_with_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.root(root)
            base = source_record('es:synthetic-descender', 'descender', {
                'present': {'yo': ['desciendo'], 'tu': ['desciendes']},
                'infinitive': ['descender'],
            })
            write(root / 'corpus/production/lexicon.json', {'records': [base]})
            write(root / 'corpus/inventory.json', {'entries': [
                entry('es:entry-transcender', 'transcender'),
            ]})
            write(root / 'corpus/production/matches.json', {'entries': [{
                **entry('es:entry-transcender', 'transcender'), 'status': 'source-gap',
            }]})
            output = root / 'corpus/lean/gap-forms.json'
            generated = lean_gaps.generate_record(
                entry('es:entry-transcender', 'transcender'), {}, {}, RULES)
            inferred_forms = json.loads(json.dumps(generated['forms']))
            inferred_forms['present']['yo'] = ['transciendo']
            reference = {'transcender': {
                'kind': 'verb_head',
                'forms': inferred_forms,
                'explicit': {
                    'forms': {'present': {'yo': ['transciendo']}},
                    'form_sources': {'present': {'yo': [{
                        'form': 'transciendo', 'line': 7, 'lineSha256': 'a' * 64,
                        'tags': ['indicative', 'present', 'first-person', 'singular'],
                    }]}},
                    'provenance': {
                        'source_id': 'kaikki-Spanish-local',
                        'source_version': 'test-archive',
                        'entries': [{'line': 7, 'lineSha256': 'a' * 64,
                                     'kind': 'wiktionary_explicit_forms'}],
                    },
                },
            }}

            document = lean_gaps.build_gap_forms(root=root, path=output, reference=reference)

            record = document['records'][0]
            self.assertEqual(['transciendo'], record['forms']['present']['yo'])
            self.assertEqual('kaikki-Spanish-local',
                             record['provenance']['explicit_forms']['source_id'])
            self.assertEqual('test-archive',
                             record['provenance']['explicit_forms']['source_version'])
            self.assertEqual('transcender', record['base_lemma'])
            self.assertLess(
                document['reference']['coverage']['supportedCellRate'], 1.0)
            self.assertEqual(1.0,
                             document['reference']['sourceConsistency']['supportedCellRate'])

    def test_gap_manifest_rejects_untruthful_or_incomplete_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inventory, matches = self.root(root)
            record = lean_gaps.generate_record(inventory['entries'][0], {}, {}, RULES)
            document = {
                'schemaVersion': 1, 'version': lean.GAP_FORMS_VERSION,
                'inventoryHash': fingerprint(inventory),
                'sourceMatchesHash': fingerprint(matches),
                'rulesHash': fingerprint(RULES),
                'records': [record], 'unavailable': [],
            }
            path = root / 'gap-forms.json'

            forged = json.loads(json.dumps(document))
            forged['records'][0]['provenance']['kind'] = 'source_attested'
            write(path, forged)
            with self.assertRaisesRegex(ValueError, 'Invalid lean gap-form record'):
                lean.gap_forms_manifest(path)

            incomplete = json.loads(json.dumps(document))
            del incomplete['records'][0]['provenance']['rules_sha256']
            write(path, incomplete)
            with self.assertRaisesRegex(ValueError,
                                        'inference provenance is incomplete'):
                lean.gap_forms_manifest(path)

    def test_cli_root_defaults_output_under_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'corpus/lean/gap-forms.json'
            document = {
                'records': [], 'unavailable': [],
                'reference': {
                    'coverage': {'entries': 0, 'supportedCellRate': 0.0},
                    'sourceConsistency': {'entries': 0, 'supportedCellRate': 0.0},
                },
            }
            with mock.patch.object(lean_gaps, 'build_gap_forms',
                                   return_value=document) as build, \
                    mock.patch.object(sys, 'argv',
                                      ['lean_gaps', '--root', str(root)]), \
                    redirect_stdout(io.StringIO()) as stdout:
                lean_gaps.main()

            build.assert_called_once_with(root=root, path=output)
            self.assertIn(str(output), stdout.getvalue())


if __name__ == '__main__':
    unittest.main()
