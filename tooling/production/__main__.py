"""Offline rebuild: python -m tooling.production INPUTS OUTPUT [--bundle DIRECTORY]."""
import argparse
from .runner import run, bundle, invalidate_bundle, validated_review_snapshot

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('inputs')
parser.add_argument('output')
parser.add_argument('--bundle')
args = parser.parse_args()
if args.bundle:
    invalidate_bundle(args.output, args.bundle, inputs=args.inputs)
snapshot = validated_review_snapshot(args.inputs)
report = run(args.inputs, args.output, review_snapshot=snapshot)
if any(row['status'] == 'technical-error' for row in report['entries']):
    raise RuntimeError('Offline generation failed; refusing to package partial technical output')
if args.bundle:
    bundle(args.output, args.bundle, inputs=args.inputs, review_snapshot=snapshot)
print({key: value for key, value in report.items() if key != 'entries'})
