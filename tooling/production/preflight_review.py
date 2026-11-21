"""Validate a single saved review before a corpus rebuild; no model or network."""
import argparse
from pathlib import Path
from tooling.corpus.common import read
from tooling.production.runner import preflight_review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact',type=Path)
    parser.add_argument('--inputs',type=Path,default=Path('corpus/production'))
    args = parser.parse_args()
    preflight_review(read(args.artifact),args.inputs)
    print('Review preflight passed')


if __name__ == '__main__':
    main()
