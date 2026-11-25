"""Developer-only structural validation and exact content/context binding."""
from .common import fingerprint, require, keys, strings
from .inventory import build_definition, cell_id, context


def targets(entry):
    return [entry['id']] + [cell_id(entry['id'], u['useId']) for u in build_definition()['requiredUses']]


def bindings(entry, candidate):
    """Each cell binds forms + every gloss + context. Eligibility binds source identity."""
    result = {entry['id']: fingerprint({'id': entry['id'], 'lemma': entry['lemma'], 'scope': 'eligibility-v1'})}
    cells = {x['id']: x for x in candidate['detail']['cells']}
    for use in build_definition()['requiredUses']:
        target = cell_id(entry['id'], use['useId'])
        result[target] = fingerprint({'context': context(entry, use), 'cell': cells.get(target),
            'content': {p['userLanguage']: p['cells'].get(target) for p in candidate['contents']}})
    return result


def validate_candidate(entry, candidate, required_uses=None, *, complete=True, require_gloss=True):
    """Return named failures rather than concealing them under an exception."""
    uses = build_definition()['requiredUses'] if required_uses is None else required_uses
    expected = [cell_id(entry['id'], use['useId']) for use in uses]
    issues = []
    def check(target, name, operation):
        try:
            operation()
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            issues.append({'target': target, 'check': name, 'reason': str(error)})
    def envelope():
        keys(candidate, ['detail', 'contents'])
        detail = candidate['detail']
        keys(detail, ['schemaVersion', 'entryId', 'cells'])
        require(type(detail['schemaVersion']) is int and detail['schemaVersion'] == 1, 'Detail schema version')
        require(detail['entryId'] == entry['id'] and isinstance(detail['cells'], list), 'Detail identity/cells')
        require(len({c['id'] for c in detail['cells']}) == len(detail['cells']), 'Duplicate cell IDs')
        require(isinstance(candidate['contents'], list), 'Expected content packs')
        languages = [p['userLanguage'] for p in candidate['contents']]
        require(languages == build_definition()['availableUserLanguages'], 'Incomplete/duplicate/unexpected languages')
        expected_ids = set(expected)
        actual_ids = {c['id'] for c in detail['cells']}
        require(actual_ids <= expected_ids, 'Extra required cells')
        if complete:
            require(actual_ids == expected_ids, 'Missing required cells')
        for pack in candidate['contents']:
            keys(pack, ['schemaVersion', 'entryId', 'userLanguage', 'cells'])
            require(type(pack['schemaVersion']) is int and pack['schemaVersion'] == 1, 'Content schema version')
            require(pack['entryId'] == entry['id'], 'Content identity')
            require(set(pack['cells']) == actual_ids, 'Missing/extra gloss cells')
    check(entry['id'], 'structure', envelope)
    try:
        cells = {c['id']: c for c in candidate['detail']['cells']}
        packs = candidate['contents']
    except (KeyError, TypeError):
        return issues
    uses_by_id = {cell_id(entry['id'], use['useId']): use for use in uses}
    targets = expected if complete else [target for target in cells if target in uses_by_id]
    for target in sorted(targets):
        use = uses_by_id[target]
        def cell_check():
            cell = cells[target]
            keys(cell, ['id', 'useId', 'categoryId', 'realization'], ['profileId', 'subjectId'])
            require({k: v for k, v in cell.items() if k not in ['id', 'realization']} == use, 'Cell context/reference mismatch')
            realization = cell['realization']
            require(realization['kind'] in ['forms', 'absence'], 'Unknown realization')
            keys(realization, ['kind', 'alternatives'] if realization['kind'] == 'forms' else ['kind'])
            if realization['kind'] == 'forms':
                strings(realization['alternatives'])
            for pack in packs:
                meaning = pack['cells'][target]
                keys(meaning, ['glosses'], ['absenceExplanation'])
                strings(meaning['glosses'], empty=realization['kind'] == 'absence' or not require_gloss)
                if realization['kind'] == 'absence':
                    require(isinstance(meaning.get('absenceExplanation'), str) and meaning['absenceExplanation'].strip(), 'Absence requires explanation')
                else:
                    require('absenceExplanation' not in meaning, 'Forms cannot have absence explanation')
        check(target, 'structure', cell_check)
    return issues
