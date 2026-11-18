"""Assemble independently validated generation fragments without inventing missing cells."""
from .common import require, fingerprint
from .inventory import build_definition, cell_id, requirements_hash
from .validation import validate_candidate


def assemble_fragments(entry, fragments):
    uses = build_definition()['requiredUses']
    by_cell = {cell_id(entry['id'], use['useId']): use for use in uses}
    cells, meanings, hashes = {}, {language: {} for language in build_definition()['availableUserLanguages']}, []
    for fragment in fragments:
        job, candidate = fragment['job'], fragment['candidate']
        require(job['role'] == 'generate' and job['targets'][0] == entry['id'], 'Wrong generation fragment identity')
        require(job['requirementsHash'] == requirements_hash(), 'Stale generation requirements')
        ids = job['targets'][1:]
        require(ids and set(ids) <= set(by_cell) and len(ids) == len(set(ids)), 'Invalid generation fragment scope')
        require(not validate_candidate(entry, candidate, [by_cell[i] for i in ids]), 'Malformed generation fragment')
        require(not set(ids) & set(cells), 'Overlapping generation fragments; select one version per cell')
        cells.update({cell['id']: cell for cell in candidate['detail']['cells']})
        for pack in candidate['contents']:
            meanings[pack['userLanguage']].update(pack['cells'])
        hashes.append(fingerprint(job))
    require(set(cells) == set(by_cell), 'Missing required generation fragments')
    result = {'detail': {'schemaVersion': 1, 'entryId': entry['id'], 'cells': [cells[i] for i in by_cell]},
              'contents': [{'schemaVersion': 1, 'entryId': entry['id'], 'userLanguage': language,
                            'cells': meanings[language]} for language in meanings]}
    require(not validate_candidate(entry, result), 'Assembled candidate failed structural validation')
    return result


def normalize_envelope(answer):
    """One lossless adapter for observed flat envelopes; never change linguistic content."""
    if isinstance(answer, dict) and set(answer) == {'schemaVersion', 'entryId', 'cells', 'contents'}:
        normalized = {'detail': {k: answer[k] for k in ['schemaVersion', 'entryId', 'cells']},
                      'contents': answer['contents']}
        return normalized, [{'operation': 'wrap-flat-detail', 'inputHash': fingerprint(answer),
                              'outputHash': fingerprint(normalized)}]
    return answer, []


def extract_generation(job, response):
    """Recover only observed lossless generation envelopes; reviews remain strict."""
    import json
    from .jobs import extract, response_text
    require(job['role'] == 'generate', 'Generation envelope adapters cannot interpret reviews')
    text = response_text(job, response)
    try:
        answer = extract(job, response)
        return normalize_envelope(answer)
    except json.JSONDecodeError:
        pass
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate generated JSON key')
            result[key] = value
        return result
    decoder = json.JSONDecoder(object_pairs_hook=unique)
    first, offset = decoder.raw_decode(text.lstrip())
    require(isinstance(first, dict) and set(first) == {'schemaVersion', 'entryId', 'cells'}, 'Unrecognized generation envelope')
    remainder = text.lstrip()[offset:].strip()
    if remainder.startswith(',"contents":'):
        answer = json.loads('{"detail":' + text.strip(), object_pairs_hook=unique)
        operation = 'restore-outer-detail-object'
    else:
        second, offset = decoder.raw_decode(remainder)
        require(not remainder[offset:].strip() and isinstance(second, dict)
                and set(second) == {'schemaVersion', 'entryId', 'userLanguage', 'cells'}, 'Unrecognized extra generation data')
        answer = {'detail': first, 'contents': [second]}
        operation = 'join-detail-and-language-pack'
    return answer, [{'operation': operation, 'inputTextHash': fingerprint(text), 'outputHash': fingerprint(answer)}]
