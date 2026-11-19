"""Offline rebuild: python -m tooling.production INPUTS OUTPUT [--bundle DIRECTORY]."""
import argparse
from .runner import run, bundle

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('inputs')
parser.add_argument('output')
parser.add_argument('--bundle')
args = parser.parse_args()
report = run(args.inputs, args.output)
if args.bundle:
    bundle(args.output, args.bundle, inputs=args.inputs)
print({key: value for key, value in report.items() if key != 'entries'})
