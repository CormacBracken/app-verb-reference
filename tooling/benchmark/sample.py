"""Reproduce and verify the benchmark's frozen inventory selection, offline."""
import argparse
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = 20261119
CHALLENGES = 'ser arrepentirse llover hablar comer vivir tener estar poder hacer haber decir dar ir ver querer seguir saber poner conocer dormir pedir jugar buscar leer'.split()


def select(inventory):
    entries = inventory['entries']
    by_lemma = {entry['lemma']: entry for entry in entries}
    challenges = [by_lemma[lemma] for lemma in CHALLENGES]
    excluded = {entry['id'] for entry in challenges}
    rng = random.Random(SEED)
    boundaries = [0, len(entries) // 3, 2 * len(entries) // 3, len(entries)]
    ranks = {entry['id']: index + 1 for index, entry in enumerate(entries)}
    def stratum(rank):
        return 'top' if rank <= boundaries[1] else 'middle' if rank <= boundaries[2] else 'bottom'
    selected = []
    for index, label in enumerate(['top', 'middle', 'bottom']):
        eligible = [entry for entry in entries[boundaries[index]:boundaries[index + 1]] if entry['id'] not in excluded]
        for entry in rng.sample(eligible, 25):
            selected.append(dict(entry, stratum=label, cohort='sampled', rank=ranks[entry['id']]))
    selected.extend(dict(entry, stratum=stratum(ranks[entry['id']]), cohort='challenge', rank=ranks[entry['id']]) for entry in challenges)
    return {'schema_version': 1, 'seed': SEED, 'inventory_size': len(entries),
            'procedure': 'Split pinned frequency order at floor(N/3), floor(2N/3); exclude 25 declared challenges before random.Random(seed).sample of 25 per third; append challenges in declared order.',
            'challenge_lemmas': CHALLENGES, 'entries': selected,
            'inventory_sha256': hashlib.sha256(json.dumps(inventory, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()}


def verify(sample, inventory):
    expected = select(inventory)
    if sample != expected:
        raise ValueError('Frozen sample differs from reproducible selection')
    if len(sample['entries']) != 100 or len({entry['id'] for entry in sample['entries']}) != 100:
        raise ValueError('Sample must contain exactly 100 distinct inventory IDs')
    return hashlib.sha256(json.dumps(sample, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Verify frozen sample (default); never rewrite it')
    args = parser.parse_args()
    sample = json.loads((ROOT / 'corpus/benchmark/sample.json').read_text())
    inventory = json.loads((ROOT / 'corpus/inventory.json').read_text())
    print(json.dumps({'entries': 100, 'sample_sha256': verify(sample, inventory)}))


if __name__ == '__main__':
    main()
