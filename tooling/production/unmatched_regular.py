"""Prepare explicit inferred assignments from a verified saved paid batch.

Usage: python -m tooling.production.unmatched_regular BATCH
Writes BATCH-unmatched-assignments.json only; never imports, approves, dispatches,
or changes the active lexicon. Independent lexical review remains required.

Initially limited to plain -ar stems (excluding -iar/-uar and spelling-changing
-car/-gar/-zar). Every dictionary entry must have exactly the same unqualified
es-verb head attesting all three regular diagnostics. Other cases stay rejected;
this is evidence-supported inference, not full-paradigm dictionary attestation.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import tempfile
from pathlib import Path

from tooling.corpus.common import canonical, fingerprint, keys, read, require, strings
from tooling.production import enrichment as paid
from tooling.production.runner import expand_production_entry, mechanical

REASON = 'non-exact source assignment pending'


def regular_diagnostics(lemma: str, evidence: dict, rules: dict) -> dict:
    """Source-only prefilter, also enforced during preparation.

    Evidence must be verified against pinned originals by the caller. A pass
    establishes eligibility for inference only, never lexical approval.
    """
    require(re.fullmatch(r'[a-zñ]+ar', lemma) and not lemma.endswith(('car', 'gar', 'zar', 'iar', 'uar')),
            'Outside conservative ordinary regular -ar scope')
    model = rules['regular']['regular-ar']
    diagnostics = {'presentYo': lemma[:-2] + model['present'][0],
                   'preteriteYo': lemma[:-2] + model['preterite'][0],
                   'participle': lemma[:-2] + model['participle']}
    expected = (f"{lemma} (first-person singular present {diagnostics['presentYo']}, "
                f"first-person singular preterite {diagnostics['preteriteYo']}, "
                f"past participle {diagnostics['participle']})")
    entries = evidence['entries'].get(lemma, [])
    require(entries, 'Missing dictionary diagnostics')
    for item in entries:
        source = item['sourceEntry']
        require(source.get('word') == lemma and source.get('pos') == 'verb', 'Dictionary headword mismatch')
        require(source.get('head_templates') == [{'name': 'es-verb', 'args': {}, 'expansion': expected}],
                'Dictionary must attest exactly three matching regular diagnostics without alternatives')
        require(source.get('senses') and all(
            set(s.get('tags', [])) <= {'transitive', 'intransitive', 'ambitransitive'}
            for s in source['senses']), 'Restricted dictionary sense requires targeted escalation')
        plain_labels = {'transitive', 'intransitive', 'ambitransitive'}
        for scope in [source, *source['senses']]:
            raw_tags, raw_glosses = scope.get('raw_tags', []), scope.get('raw_glosses', [])
            strings(raw_tags, empty=True)
            strings(raw_glosses, empty=True)
            require(all(tag.strip().casefold() in plain_labels for tag in raw_tags),
                    'Unrecognized or restricted raw dictionary label requires escalation')
            for gloss in raw_glosses:
                labels = re.findall(r'\(([^()]*)\)|\[([^\[\]]*)\]', gloss)
                unlabeled = re.sub(r'\([^()]*\)|\[[^\[\]]*\]', '', gloss)
                require(not any(char in unlabeled for char in '()[]') and
                        all((parenthetical or bracketed).strip().casefold() in plain_labels
                            for parenthetical, bracketed in labels) and
                        not re.search(r'\b(?:reflexive(?:ly)?|pronominal(?:ly)?|impersonal(?:ly)?|'
                                      r'defective|stative|auxiliary|restricted)\b', gloss, re.IGNORECASE),
                        'Unrecognized or restricted raw dictionary gloss label requires escalation')
    return diagnostics


def _record(proposal, entry, evidence, job, name, rules, templates, requirements):
    keys(proposal, ('entry_id', 'lemma', 'english', 'senses', 'usage_restrictions', 'unresolved'))
    strings(proposal['unresolved'], empty=True)
    strings(proposal['usage_restrictions'], empty=True)
    require(not proposal['unresolved'], 'Unresolved proposal requires targeted escalation')
    english = proposal['english']
    keys(english, ('base', 'third', 'past', 'participle', 'gerund'))
    require(all(isinstance(s, str) and s.strip() for s in english.values()), 'Missing English lexical forms')
    require(isinstance(proposal['senses'], list) and proposal['senses'], 'Missing selected sense')
    for sense in proposal['senses']:
        keys(sense, ('id', 'meaning'))
        require(all(isinstance(s, str) and s.strip() for s in sense.values()), 'Missing sense identity/meaning')
    lemma = entry['lemma']
    selected_text = ' '.join(list(english.values()) +
                             [text for sense in proposal['senses'] for text in sense.values()] +
                             proposal['usage_restrictions'])
    scope_markers = (r'\b(?:reflexive(?:ly)?|pronominal(?:ly)?|impersonal(?:ly)?|oneself|myself|yourself|himself|herself|'
                     r'itself|ourselves|yourselves|themselves)\b|\b' + re.escape(lemma + 'se') + r'\b')
    require(not re.search(scope_markers, selected_text, re.IGNORECASE),
            'Explicit reflexive, pronominal or impersonal selected scope requires targeted escalation')
    grammatical_terms = r'(?:forms?|persons?|tenses?|imperatives?|commands?|subjunctive|progressive|gerund|participles?|singular|plural)'
    restriction_markers = (r'\b(?:restricted|defective|stative|auxiliary)\b|'
        r'\b(?:only|no|without)\b[^.;\n]{0,60}\b' + grammatical_terms + r'\b|'
        r'\b' + grammatical_terms + r'\b[^.;\n]{0,60}\b(?:only|unavailable|missing|unsupported|incompatible)\b')
    require(not any(re.search(restriction_markers, note, re.IGNORECASE)
                    for note in proposal['usage_restrictions']),
            'Explicit grammatical restriction requires targeted escalation')
    diagnostics = regular_diagnostics(lemma, evidence, rules)
    model = rules['regular']['regular-ar']
    prefix = 'corpus/production/highest-frequency/' + name
    record = {'entry_id': entry['id'], 'lemma': lemma, 'version': 'production-unmatched-regular-1',
              'base_lemma': lemma, 'pronominal': False, 'paradigm': 'regular-ar',
              'english': copy.deepcopy(english), 'senses': copy.deepcopy(proposal['senses']),
              'usage_restrictions': copy.deepcopy(proposal['usage_restrictions']), 'unresolved': [], 'forms': {}, 'overrides': {}, 'gloss_overrides': {},
              'impersonal': {'kind': 'absence', 'explanation':
                  'In the selected ordinary personal use a grammatical subject applies; no dedicated subjectless form is assigned.'},
              'status': 'ready_for_independent_review',
              'provenance': {'kind': 'inferred', 'assignment': 'regular-ar',
                  'evidence': prefix + '-evidence.json#entries/' + lemma,
                  'generation_request_hash': fingerprint(read(paid.DEST/(name+'-job.json'))), 'dictionary_evidence_hash': fingerprint(evidence),
                  'proposal_hash': fingerprint(proposal), 'regular_model_hash': fingerprint(model),
                  'lexical_decisions': 'Saved paid generation proposal; generation is not approval.',
                  'inference': 'Ordinary regular -ar inferred from matching dictionary present yo, preterite yo and participle; independent review required.'}}
    for use in requirements['build']['requiredUses']:
        if use.get('subjectId') == 'es:nosotros' and use['categoryId'] in ('es:affirmative-command', 'es:negative-command'):
            record['gloss_overrides'][use['useId']] = ['let us ' +
                ('not ' if use['categoryId'] == 'es:negative-command' else '') + english['base'] + '!']
    result = expand_production_entry(record, requirements, rules, templates)
    require(not result['unresolved'] and len(result['candidate']['detail']['cells']) == 279 and
            not mechanical(entry, result['candidate'], requirements['build']['requiredUses']),
            'Candidate fails complete 279-use mechanical expansion')
    return record, diagnostics


def prepare(name: str) -> Path:
    """Verify saved inputs and exclusively create a separate assignment artifact.

    Invalid batch identities abort. Unsupported lexical cases are retained in
    rejected with original proposals; none are silently marked resolved.
    """
    require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', name), 'Invalid saved batch name')
    destination = paid.DEST / (name + '-unmatched-assignments.json')
    require(not destination.is_symlink(), 'Assignment destination must not be a symlink')
    generated, evidence, job = paid.saved_batch(name)
    receipts = [call for call in read(paid.DEST / 'paid-usage.json')['calls'] if call.get('name') == name]
    require(len(receipts) == 1, 'Expected single saved receipt')
    response = paid.load_response(paid.DEST,name,receipts[0])
    manifest = read(paid.DEST/(name+'-job.json'))
    require(len(receipts) == 1 and all(receipts[0].get(key) == expected for key, expected in {
        'status': 'response saved', 'requestHash': fingerprint(manifest), 'responseHash': fingerprint(response),
        'verifiedSourceHash': fingerprint(evidence), 'sourceArchiveHash': evidence['archive']['sha256']
    }.items()) and json.loads(response['choices'][0]['message']['content']) == generated,
            'Missing exact response-saved receipt binding')
    requested = json.loads(job['body']['messages'][1]['content'])
    decisions = generated['records']
    requested_pairs = [(x['entry_id'], x['lemma']) for x in requested]
    decision_pairs = [(x['entry_id'], x['lemma']) for x in decisions]
    require(requested_pairs and len(set(requested_pairs)) == len(requested_pairs) and
            len({p[0] for p in requested_pairs}) == len(requested_pairs) and
            len({p[1] for p in requested_pairs}) == len(requested_pairs) and
            len(decision_pairs) == len(requested_pairs) and set(decision_pairs) == set(requested_pairs),
            'Missing/extra/duplicate saved proposal identity')
    require(set(evidence['entries']) == {p[1] for p in requested_pairs}, 'Extra/missing dictionary evidence identity')
    root = paid.ROOT
    inputs = root / 'corpus/production'
    inventory = {x['id']: x for x in read(root / 'corpus/inventory.json')['entries'][:3431]}
    matches = {x['id']: x for x in read(inputs / 'matches.json')['entries']}
    pending = {x['id']: x for x in read(paid.DEST / 'routine-selection.json')['pending']}
    existing = {x['entry_id'] for x in read(inputs / 'lexicon.json')['records']}
    rules, templates = (read(inputs / (key + '.json')) for key in ('rules', 'templates'))
    requirements = read(root / 'corpus/requirements.json')
    assignments, rejected = [], []
    for proposal in decisions:
        identity, lemma = proposal['entry_id'], proposal['lemma']
        require(identity in inventory and inventory[identity]['lemma'] == lemma,
                'Proposal differs from current highest-cohort identity')
        entry = inventory[identity]
        require(matches.get(identity, {}).get('status') == 'source-gap' and
                pending.get(identity, {}).get('reason') == REASON and
                all(pending[identity].get(k) == entry[k] for k in ('id', 'lemma', 'count')),
                'Expected current frequency-bound pending source gap')
        try:
            require(identity not in existing, 'Existing lexical record requires separate disposition')
            record, diagnostics = _record(proposal, entry, evidence, job, name, rules, templates, requirements)
        except ValueError as error:
            rejected.append({'entryId': identity, 'headword': lemma, 'frequency': entry['count'],
                             'reason': str(error), 'originalProposal': copy.deepcopy(proposal)})
            continue
        assignments.append({'entryId': identity, 'headword': lemma, 'frequency': entry['count'],
                            'assignmentStatus': 'inferred', 'diagnostics': diagnostics,
                            'originalProposal': copy.deepcopy(proposal), 'lexicalRecord': record})
    artifact = {'schemaVersion': 1, 'status': 'pending_independent_review',
                'generationRequestHash': fingerprint(read(paid.DEST/(name+'-job.json'))), 'dictionaryEvidenceHash': fingerprint(evidence),
                'originalDecisions': generated, 'assignments': assignments, 'rejected': rejected}
    temporary = None
    try:
        payload = canonical(artifact)
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.' + destination.name + '.',
                                         suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            if stream.write(payload) != len(payload):
                raise OSError('Incomplete temporary assignment write')
            stream.flush()
            os.fsync(stream.fileno())
        # Hard-link publication is atomic and fails if the destination exists.
        os.link(temporary, destination)
        directory = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', help='Saved paid generation batch name')
    args = parser.parse_args()
    print(prepare(args.name))
