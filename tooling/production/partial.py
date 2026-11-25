"""Lean-only expansion that keeps forms when an English rendering is unavailable.

The review-bound benchmark expander and production wrapper remain unchanged; this
module recovers only unresolved uses that become expandable when a temporary
sentinel gloss is supplied. Generated representative entries are not linguistic
review candidates, so a missing gloss stays visibly empty instead of discarding
the already resolved form.
"""
from copy import deepcopy

from tooling.corpus.common import fingerprint, require
from tooling.production.runner import expand_production_entry


MISSING_GLOSS = '\x00lean-missing-gloss\x00'


def _contains_missing_gloss(value):
    if isinstance(value, str):
        return MISSING_GLOSS in value
    if isinstance(value, dict):
        return any(_contains_missing_gloss(item) for item in value.values())
    if isinstance(value, (list, tuple)):
        return any(_contains_missing_gloss(item) for item in value)
    return False


def _unresolved_uses(unresolved, uses):
    reasons = tuple(unresolved)
    return [use['useId'] for use in uses
            if any(reason.startswith(use['useId'] + ': ') for reason in reasons)]


def _shield_glosses(record, uses):
    """Supply a sentinel gloss without changing the saved lexical record."""
    shielded = deepcopy(record)
    overrides = dict(shielded.get('gloss_overrides', {}))
    shielded['gloss_overrides'] = overrides
    for use_id in uses:
        overrides[use_id] = [MISSING_GLOSS]
        for field in ('overrides', 'restrictions'):
            decisions = shielded.get(field)
            if isinstance(decisions, dict) and isinstance(decisions.get(use_id), dict):
                decision = dict(decisions[use_id])
                decision.pop('glosses', None)
                decisions[use_id] = decision
    return shielded


def expand_generated_entry(record, requirements, rules, templates):
    """Expand a generated entry, retaining forms whose only gap is the gloss."""
    uses = requirements['build']['requiredUses']
    strict = expand_production_entry(record, requirements, rules, templates)
    unresolved = _unresolved_uses(strict['unresolved'], uses)
    if not unresolved:
        return strict
    result = expand_production_entry(_shield_glosses(record, unresolved),
                                     requirements, rules, templates)
    cells = {cell['id']: cell for cell in result['candidate']['detail']['cells']}
    for cell_id, content in result['candidate']['contents'][0]['cells'].items():
        glosses = content.get('glosses')
        if not isinstance(glosses, list):
            continue
        visible = [gloss for gloss in glosses
                   if not (isinstance(gloss, str) and MISSING_GLOSS in gloss)]
        if visible == glosses:
            continue
        content['glosses'] = visible
        trace = result['dependencies']['cells'][cell_id]
        trace['glossStatus'] = 'unavailable'
        trace['outputHash'] = fingerprint({'cell': cells[cell_id], 'content': content})
    require(not _contains_missing_gloss(result['candidate']),
            'Generated candidate leaked its missing-gloss sentinel')
    return result
