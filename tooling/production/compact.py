"""Compact, lossless entry payloads for on-demand offline bundling.

The public runtime contracts stay unchanged. Packaging stores each grammatical
cell once by required-use index, then reconstructs the detail/content pair when
an entry is opened. This keeps the JavaScript bundle independent of corpus size.
"""
from tooling.corpus.common import require
from tooling.corpus.inventory import cell_id


COMPACT_KEYS = frozenset({'f', 'a', 'g', 'e', 'p'})


def _use_index(uses):
    index = {use['useId']: position for position, use in enumerate(uses)}
    require(len(index) == len(uses), 'Duplicate required use identity')
    return index


def _index_key(value, limit, label):
    require(isinstance(value, str) and value.isdigit() and str(int(value)) == value,
            f'Invalid compact {label} index')
    number = int(value)
    require(number < limit, f'Compact {label} index is out of range')
    return number


def _strings(value, label):
    require(isinstance(value, list) and value and
            all(isinstance(item, str) and item.strip() for item in value) and
            len(set(value)) == len(value), f'Invalid compact {label}')
    return value


def encode_entry(candidate, uses, provenance=None):
    """Encode a validated detail/content pair without repeating cell context."""
    index = _use_index(uses)
    forms, absences, glosses, explanations = {}, [], {}, {}
    for cell in candidate['detail']['cells']:
        position = index.get(cell['useId'])
        require(position is not None, 'Entry cell has an unknown required use')
        key = str(position)
        realization = cell['realization']
        if realization['kind'] == 'forms':
            forms[key] = list(realization['alternatives'])
        elif realization['kind'] == 'absence':
            absences.append(position)
        else:
            raise ValueError('Unknown cell realization')
    content = candidate['contents'][0]
    for cell in candidate['detail']['cells']:
        key = str(index[cell['useId']])
        meaning = content['cells'][cell['id']]
        if meaning.get('glosses'):
            glosses[key] = list(meaning['glosses'])
        if meaning.get('absenceExplanation'):
            explanations[key] = meaning['absenceExplanation']
    compact = {}
    if forms:
        compact['f'] = forms
    if absences:
        compact['a'] = absences
    if glosses:
        compact['g'] = glosses
    if explanations:
        compact['e'] = explanations
    if provenance is not None:
        compact['p'] = provenance
    return compact


def decode_entry(identity, compact, uses):
    """Reconstruct the build-validated payload consumed by the app runtime."""
    require(isinstance(compact, dict) and set(compact) <= COMPACT_KEYS,
            f'Invalid compact entry: {identity}')
    index = _use_index(uses)
    forms = compact.get('f', {})
    glosses = compact.get('g', {})
    explanations = compact.get('e', {})
    absences = compact.get('a', [])
    require(isinstance(forms, dict) and isinstance(glosses, dict) and
            isinstance(explanations, dict), f'Invalid compact entry maps: {identity}')
    require(isinstance(absences, list) and
            all(type(position) is int and 0 <= position < len(uses)
                for position in absences) and
            len(absences) == len(set(absences)),
            f'Invalid compact absences: {identity}')
    form_positions = {_index_key(key, len(uses), 'form') for key in forms}
    gloss_positions = {_index_key(key, len(uses), 'gloss') for key in glosses}
    explanation_positions = {_index_key(key, len(uses), 'explanation') for key in explanations}
    require(not (form_positions & set(absences)), f'Form and absence overlap: {identity}')
    require(gloss_positions <= form_positions | set(absences),
            f'Glosses reference unavailable cells: {identity}')
    require(explanation_positions == set(absences),
            f'Absence explanations disagree with absences: {identity}')
    cells, contents, seen = [], {}, set()
    for position, use in enumerate(uses):
        key = str(position)
        if position in form_positions:
            alternatives = _strings(forms[key], f'forms: {identity}/{use["useId"]}')
            realization = {'kind': 'forms', 'alternatives': list(alternatives)}
        elif position in absences:
            realization = {'kind': 'absence'}
        else:
            continue
        identity_cell = cell_id(identity, use['useId'])
        require(identity_cell not in seen, f'Duplicate compact cell: {identity_cell}')
        seen.add(identity_cell)
        cell = dict(use, id=identity_cell, realization=realization)
        cells.append(cell)
        meaning = {'glosses': list(glosses.get(key, []))}
        if key in explanations:
            require(isinstance(explanations[key], str) and explanations[key].strip(),
                    f'Invalid compact absence explanation: {identity}')
            meaning['absenceExplanation'] = explanations[key]
        if key in glosses:
            _strings(glosses[key], f'glosses: {identity}/{use["useId"]}')
        contents[identity_cell] = meaning
    require(cells or 'p' in compact, f'Compact entry has no cells: {identity}')
    candidate = {
        'detail': {'schemaVersion': 1, 'entryId': identity, 'cells': cells},
        'contents': [{'schemaVersion': 1, 'entryId': identity,
                      'userLanguage': 'en', 'cells': contents}],
    }
    if 'p' in compact:
        require(isinstance(compact['p'], dict), f'Invalid compact provenance: {identity}')
        candidate['provenance'] = compact['p']
    return candidate


def payload_from_compact(identity, compact, uses):
    """Return the legacy detail/content payload for validation and tooling."""
    candidate = decode_entry(identity, compact, uses)
    payload = {'detail': candidate['detail'], 'content': candidate['contents'][0]}
    if 'provenance' in candidate:
        payload['provenance'] = candidate['provenance']
    return payload
