# Issue Tracker

Issues for this repository live in Beads, a local Dolt database. Use the
`bd` CLI for all task tracking; do not use GitHub Issues or local Markdown
files as a substitute.

Run `bd prime` for current workflow context and follow the repository's
Beads instructions. Common commands:

- `bd ready`: find available work.
- `bd show <id>`: inspect an issue.
- `bd create --title="..." --description="..." --type=task --priority=2`:
  create an issue.
- `bd update <id> --claim`: claim an issue.
- `bd close <id>`: close completed work.
- `bd label --help`: see label commands.

The database is the source of truth; `.beads/issues.jsonl` is a passive
export. Remote sync and pushes require explicit user authorization.
