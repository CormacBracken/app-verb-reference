"""Audit saved production approvals before lean packaging or history retirement.

Run ``python -m tooling.production.preservation`` from app/. The audit reads
saved states and entry payloads, then compares their candidate hashes with the
full lean manifest and the pinned preserved manifest. It never expands corpus
content, calls a model, or opens review evidence.

This is a saved-byte consistency check, not a full-preservation finding. A
successful run requires a separate, trusted expected approved-state identity set
and a passed saved state plus saved entry for every preserved pin. Missing
inputs make the audit incomplete and the command exits nonzero.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tooling.corpus.common import fingerprint, read
from tooling.production.lean import (
    FULL_MANIFEST,
    PRESERVED_MANIFEST,
    full_manifest,
    preserved_manifest,
)


ROOT = Path(__file__).resolve().parents[2]
STATES = ROOT / 'corpus/production/output/states'
ENTRIES = ROOT / 'corpus/production/output/entries'


def _passed(state):
    """Only the runner's passed states participate in this preservation audit."""
    review = state.get('review')
    return (state.get('status') == 'usable' and state.get('usable') is True and
            isinstance(review, dict) and review.get('passed') is True)


def _mismatch(identity, kind):
    return {'id': identity, 'kind': kind}


def _entry_name(identity):
    return identity.replace(':', '-') + '.json'


def _expected_approved_ids(path):
    """Read an explicit trusted set of approved-state identities.

    The file may be a JSON string array or an object with an ``ids`` array. An
    absent path means completeness cannot be verified; an empty set is invalid
    because it cannot establish complete approval coverage.
    """
    if path is None:
        return None
    document = read(path)
    ids = document.get('ids') if isinstance(document, dict) else document
    if not isinstance(ids, list) or not ids:
        raise ValueError('Expected approved-state set must be a non-empty array')
    if not all(isinstance(identity, str) and identity for identity in ids):
        raise ValueError('Expected approved-state set contains an invalid identity')
    if len(ids) != len(set(ids)):
        raise ValueError('Expected approved-state set contains duplicate identities')
    return set(ids)


def audit_preservation(*, states_dir=STATES, entries_dir=ENTRIES,
                       full_manifest_path=FULL_MANIFEST,
                       preserved_manifest_path=PRESERVED_MANIFEST,
                       expected_states_path=None):
    """Compare passed saved states with entries, manifests and preserved pins.

    ``expected_states_path`` must name the trusted complete expected
    approved-state identity set. Without it, or when an expected state is
    missing, the result is explicitly incomplete rather than successful.
    """
    states_dir, entries_dir = Path(states_dir), Path(entries_dir)
    for label, path in (('states', states_dir), ('entries', entries_dir)):
        if not path.is_dir():
            raise ValueError(f'Saved production {label} directory is missing: {path}')
    full = full_manifest(full_manifest_path)
    pinned = preserved_manifest(preserved_manifest_path)
    expected_ids = _expected_approved_ids(expected_states_path)
    manifest = {item['id']: item for item in full['entries']}
    preserved = {item['id']: item for item in pinned['entries']}

    mismatches, incomplete = [], []
    passed_ids, state_ids = set(), set()
    passed = ignored = entry_matches = manifest_matches = 0
    for path in sorted(states_dir.glob('*.json')):
        try:
            state = read(path)
        except (OSError, ValueError):
            mismatches.append(_mismatch(path.stem, 'invalid-state'))
            continue
        identity = state.get('id') if isinstance(state, dict) else None
        if not isinstance(identity, str) or not identity:
            mismatches.append(_mismatch(path.stem, 'invalid-state'))
            continue
        state_ids.add(identity)
        if not _passed(state):
            ignored += 1
            continue
        passed += 1
        if identity in passed_ids:
            mismatches.append(_mismatch(identity, 'duplicate-passed-state'))
            continue
        passed_ids.add(identity)
        digest = state.get('candidateHash')
        if not isinstance(digest, str) or not digest:
            mismatches.append(_mismatch(identity, 'missing-state-hash'))
            continue

        entry_path = entries_dir / _entry_name(identity)
        try:
            entry = read(entry_path)
        except FileNotFoundError:
            mismatches.append(_mismatch(identity, 'missing-entry'))
        except (OSError, ValueError):
            mismatches.append(_mismatch(identity, 'invalid-entry'))
        else:
            if fingerprint(entry) != digest:
                mismatches.append(_mismatch(identity, 'entry-hash'))
            else:
                entry_matches += 1
            detail = entry.get('detail') if isinstance(entry, dict) else None
            if not isinstance(detail, dict) or detail.get('entryId') != identity:
                mismatches.append(_mismatch(identity, 'entry-identity'))

        item = manifest.get(identity)
        if item is None:
            mismatches.append(_mismatch(identity, 'missing-manifest'))
            continue
        if item['candidateHash'] != digest:
            mismatches.append(_mismatch(identity, 'manifest-hash'))
        else:
            manifest_matches += 1

    for identity, item in manifest.items():
        if ((item['status'] == 'preserved' or
             item['provenance'].get('preserved') is True) and
                identity not in preserved):
            mismatches.append(_mismatch(identity, 'preserved-not-pinned'))

    preserved_with_state, preserved_without_state = [], []
    preserved_without_passed, preserved_without_entry = [], []
    preserved_entry_matches = 0
    for identity, item in preserved.items():
        full_item = manifest.get(identity)
        if full_item is None:
            mismatches.append(_mismatch(identity, 'preserved-missing-from-full'))
        else:
            if (full_item['status'] != 'preserved' or
                    full_item['provenance'].get('preserved') is not True):
                mismatches.append(_mismatch(identity, 'preserved-status'))
            if full_item['candidateHash'] != item['candidateHash']:
                mismatches.append(_mismatch(identity, 'preserved-manifest-hash'))
        if identity in passed_ids:
            preserved_with_state.append(identity)
        else:
            preserved_without_passed.append(identity)
            if identity not in state_ids:
                preserved_without_state.append(identity)
                incomplete.append(_mismatch(identity, 'preserved-without-saved-state'))
            else:
                incomplete.append(_mismatch(identity, 'preserved-without-passed-state'))
        entry_path = entries_dir / _entry_name(identity)
        if not entry_path.is_file():
            preserved_without_entry.append(identity)
            incomplete.append(_mismatch(identity, 'preserved-without-saved-entry'))
            continue
        try:
            entry = read(entry_path)
        except (OSError, ValueError):
            mismatches.append(_mismatch(identity, 'invalid-preserved-entry'))
            continue
        if fingerprint(entry) != item['candidateHash']:
            mismatches.append(_mismatch(identity, 'preserved-entry-hash'))
        else:
            preserved_entry_matches += 1

    missing_expected, unexpected_passed = [], []
    if expected_ids is None:
        incomplete.append(_mismatch('*', 'expected-approved-state-set-missing'))
    else:
        missing_expected = sorted(expected_ids - passed_ids)
        unexpected_passed = sorted(passed_ids - expected_ids)
        for identity in missing_expected:
            incomplete.append(_mismatch(identity, 'missing-expected-passed-state'))
        for identity in unexpected_passed:
            mismatches.append(_mismatch(identity, 'unexpected-passed-state'))
    completeness_verified = (expected_ids is not None and
                             passed_ids == expected_ids)

    return {
        'passedStates': passed,
        'ignoredStates': ignored,
        'expectedApprovedStates': (len(expected_ids) if expected_ids is not None
                                   else None),
        'missingExpectedPassedStates': missing_expected,
        'unexpectedPassedStates': unexpected_passed,
        'entryHashesMatched': entry_matches,
        'manifestHashesMatched': manifest_matches,
        'preservedEntries': len(preserved),
        'preservedWithPassedState': len(preserved_with_state),
        'preservedWithoutPassedState': preserved_without_passed,
        'preservedWithoutSavedState': preserved_without_state,
        'preservedEntryHashesMatched': preserved_entry_matches,
        'preservedWithoutSavedEntry': preserved_without_entry,
        'completenessVerified': completeness_verified,
        'ok': completeness_verified and not mismatches and not incomplete,
        'incomplete': incomplete,
        'mismatches': mismatches,
    }


def format_report(result, *, limit=8):
    """Render a bounded, plain-text report; never dump manifest JSON."""
    lines = ['Preservation audit (saved-byte consistency only; not a full-preservation finding).']
    expected = result['expectedApprovedStates']
    if expected is None:
        lines.append('Completeness: NOT VERIFIED - no trusted expected '
                     'approved-state set was supplied.')
    elif result['completenessVerified']:
        lines.append(f"Completeness: expected approved-state set matched "
                     f"({result['passedStates']}/{expected}).")
    else:
        lines.append(f"Completeness: INCOMPLETE - "
                     f"{len(result['missingExpectedPassedStates'])} of {expected} "
                     f"expected approved states lack a passed saved state.")
        if result['unexpectedPassedStates']:
            lines.append(f"Unexpected passed states: "
                         f"{len(result['unexpectedPassedStates'])}.")
    lines.extend([
        (f"Observed: {result['passedStates']} passed states; "
         f"{result['ignoredStates']} non-passed states ignored."),
        (f"Entry hashes: {result['entryHashesMatched']}/{result['passedStates']} matched; "
         f"manifest hashes: {result['manifestHashesMatched']}/{result['passedStates']} matched."),
        (f"Preserved pins: {result['preservedEntries']}; "
         f"{result['preservedWithPassedState']} with a passed saved state; "
         f"{result['preservedEntryHashesMatched']}/{result['preservedEntries']} "
         f"saved entry hashes matched; "
         f"{len(result['preservedWithoutSavedEntry'])} without a saved entry."),
    ])
    missing = result['preservedWithoutPassedState']
    if missing:
        shown = ', '.join(missing[:limit])
        if len(missing) > limit:
            shown += f", ... {len(missing) - limit} more"
        lines.append(f"Preserved without passed state: {len(missing)} ({shown})")
    incomplete = result['incomplete']
    if incomplete:
        lines.append(f"Incomplete checks: {len(incomplete)}")
        for item in incomplete[:limit]:
            lines.append(f"- {item['id']}: {item['kind']}")
        if len(incomplete) > limit:
            lines.append(f"- ... {len(incomplete) - limit} more")
    mismatches = result['mismatches']
    if not mismatches:
        lines.append('Mismatches: 0')
    else:
        lines.append(f"Mismatches: {len(mismatches)}")
        for item in mismatches[:limit]:
            lines.append(f"- {item['id']}: {item['kind']}")
        if len(mismatches) > limit:
            lines.append(f"- ... {len(mismatches) - limit} more")
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--states', type=Path, default=STATES)
    parser.add_argument('--entries', type=Path, default=ENTRIES)
    parser.add_argument('--full-manifest', type=Path, default=FULL_MANIFEST)
    parser.add_argument('--preserved-manifest', type=Path, default=PRESERVED_MANIFEST)
    parser.add_argument('--expected-approved-states', '--expected-states',
                        dest='expected_states', type=Path, default=None,
                        help='Trusted JSON array or {"ids": [...]} of passed-state identities')
    parser.add_argument('--limit', type=int, default=8, help='Maximum entries shown per section')
    args = parser.parse_args(argv)
    try:
        result = audit_preservation(
            states_dir=args.states, entries_dir=args.entries,
            full_manifest_path=args.full_manifest,
            preserved_manifest_path=args.preserved_manifest,
            expected_states_path=args.expected_states)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'Preservation audit could not run: {error}')
        return 2
    print(format_report(result, limit=max(1, args.limit)))
    if result['mismatches']:
        return 1
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
