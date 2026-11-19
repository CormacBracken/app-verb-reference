"""Run ``python -m tooling.benchmark --help`` for the offline benchmark commands."""
import argparse
import json
from pathlib import Path
from .runner import run, evaluate
from .review import prepare


def main():
    parser = argparse.ArgumentParser(description='Replacement benchmark; no legacy generator or review jobs.')
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('run', help='Expand all 100 saved lexical records without model access')
    build.add_argument('inputs', type=Path)
    build.add_argument('output', type=Path)
    build.add_argument('--inventory', type=Path, default=Path('corpus/inventory.json'))
    build.add_argument('--requirements', type=Path, default=Path('corpus/requirements.json'))
    review = commands.add_parser('prepare-review', help='Prepare exact compact jobs and cost estimate; sends nothing')
    review.add_argument('inputs', type=Path)
    review.add_argument('output', type=Path)
    review.add_argument('--requirements', type=Path, default=Path('corpus/requirements.json'))
    evaluation = commands.add_parser('evaluate', help='Score saved outputs against independently frozen references')
    evaluation.add_argument('inputs', type=Path)
    evaluation.add_argument('output', type=Path)
    evaluation.add_argument('--requirements', type=Path, default=Path('corpus/requirements.json'))
    evaluation.add_argument('--key', type=Path, default=Path('corpus/benchmark/evaluation/reference-key.json'))
    args = parser.parse_args()
    if args.command == 'run':
        report = run(args.inputs, args.output, args.inventory, args.requirements)
        print(json.dumps({k: report[k] for k in ('expectedEntries', 'expectedCells', 'renderedCells', 'acceptedEntries', 'recommendation')}))
    elif args.command == 'evaluate':
        report = evaluate(args.inputs, args.output, args.key, args.requirements)
        print(json.dumps({'accepted': report['acceptedEntries'], 'scores': report['referenceScores']['totals'], 'seeds': report['seededFaults']}))
    else:
        plan = prepare(args.inputs, args.output, args.requirements)
        print(json.dumps({'jobs': len(plan['jobs']), 'maxCostUSD': plan['maxCostUSD']}))


if __name__ == '__main__':
    main()
