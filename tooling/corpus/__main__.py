"""Import the pinned CORPES snapshot. Per-entry review workflow has been retired."""
import argparse
from pathlib import Path

from .common import fingerprint, read, write
from .source import import_source, validate_inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    command = sub.add_parser('import')
    command.add_argument('source')
    command.add_argument('out')
    command.add_argument('--previous')
    args = parser.parse_args()
    artifact = import_source(args.source, read(args.previous) if args.previous else None)
    validate_inventory(artifact)
    write(args.out, artifact)
    print(f"Imported {len(artifact['entries'])} candidates; quarantined {len(artifact['quarantine'])}; {fingerprint(artifact)}")


if __name__ == '__main__':
    main()
