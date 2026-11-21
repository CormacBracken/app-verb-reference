"""Run a deterministic job with bounded waits, a log and a compact handoff."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
from tooling.production.runner import atomic_write


def run(command, directory):
    directory.mkdir(parents=True,exist_ok=True)
    log = directory/'job.log'
    status = directory/'job-status.json'
    def checkpoint(state, **extra):
        row = {'state':state,'command':command,'log':str(log.resolve()),
               'updatedAt':datetime.now(timezone.utc).isoformat(),**extra}
        atomic_write(status,row)
        print(row,flush=True)
    with log.open('a') as output:
        checkpoint('starting')
        try:
            with subprocess.Popen(command,stdout=output,stderr=subprocess.STDOUT) as process:
                checkpoint('running',pid=process.pid)
                while True:
                    try:
                        code = process.wait(timeout=60)
                        break
                    except subprocess.TimeoutExpired:
                        checkpoint('running',pid=process.pid)
            checkpoint('succeeded' if code == 0 else 'failed',exitCode=code)
            return code
        except OSError as error:
            checkpoint('failed',error=str(error))
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('command',nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('A command is required')
    raise SystemExit(run(command,args.directory))


if __name__ == '__main__':
    main()
