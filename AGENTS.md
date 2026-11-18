# Agent Instructions

This project uses **bd** (beads) for issue tracking. Run `bd prime` for full workflow context.

## Git commit policy

This is a portfolio project: preserve a readable history as the work happens.
Commit completed work at meaningful milestones, typically at the end of each
session; split larger sessions into coherent commits rather than accumulating
one large checkpoint. This applies to code, planning decisions, research,
prototypes, documentation, and retained worktree artifacts.

This policy is standing authorization for local commits without asking again,
including during wayfinder sessions. It supersedes older no-commit defaults in
tracker notes or generated guidance. Follow an explicit user request to leave
work uncommitted.

Before committing, run checks appropriate to the changes, review the staged
diff, and stage only work belonging to the task. Preserve unrelated changes.
Use descriptive commit messages and report the commit hashes and any remaining
uncommitted work at handoff. If work cannot be committed, explain why.

Pushes and Dolt remote sync still require explicit user authorization.

## Selectable questions in Codex

When using `wayfinder`, `grilling`, `grill-with-docs`, or `grill-me` in Codex
outside Plan mode, ask questions through `request_user_input_async` with
selectable options. Put the recommended option first and label it
“(Recommended)”; explain relevant tradeoffs in the question. Wait for the
user's answers before proceeding with decisions that depend on them.

## Subagent tool-access workaround

When delegation is authorized, explicitly use `fork_turns: "none"` for
`collaboration.spawn_agent`. Full-history forks reported no callable tools in
repeated probes; fresh-context agents successfully used shell and web tools.
Pass the task, repository path, applicable instructions/skill paths, constraints,
and expected output explicitly. Have the child verify a real tool call before
substantial work. This workaround does not itself authorize delegation.
For reproduction or reassessment, read
[the diagnosis](docs/diagnostics/subagent-tool-access.md); the underlying bug
remains open as **Investigate missing tool access in spawned subagents**.

> **Architecture in one line:** Issues live in a local Dolt database
> (`.beads/dolt/`); cross-machine sync uses `bd dolt push/pull` (a
> git-compatible protocol), stored under `refs/dolt/data` on your git
> remote — separate from `refs/heads/*` where your code lives.
> `.beads/issues.jsonl` is a passive export, not the wire protocol.
>
> See [sync-concepts](https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md)
> for the one-screen overview and anti-patterns (don't treat JSONL as the
> source of truth; don't `bd import` during normal operation; don't
> reach for third-party Dolt hosting before trying the default).

## Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work atomically
bd close <id>         # Complete work
bd dolt push          # Push beads data to remote
```

## Non-Interactive Shell Commands

**ALWAYS use non-interactive flags** with file operations to avoid hanging on confirmation prompts.

Shell commands like `cp`, `mv`, and `rm` may be aliased to include `-i` (interactive) mode on some systems, causing the agent to hang indefinitely waiting for y/n input.

**Use these forms instead:**
```bash
# Force overwrite without prompting
cp -f source dest           # NOT: cp source dest
mv -f source dest           # NOT: mv source dest
rm -f file                  # NOT: rm file

# For recursive operations
rm -rf directory            # NOT: rm -r directory
cp -rf source dest          # NOT: cp -r source dest
```

**Other commands that may prompt:**
- `scp` - use `-o BatchMode=yes` for non-interactive
- `ssh` - use `-o BatchMode=yes` to fail instead of prompting
- `apt-get` - use `-y` flag
- `brew` - use `HOMEBREW_NO_AUTO_UPDATE=1` env var

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:1105d646 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Repository policy

Use the Git commit policy above for local commits. Generic Beads profiles do
not change this repository's standing authorization or remote-sync limits.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Commit completed work** - Follow the Git commit policy above; inspect `git status` after committing. Push or sync remotely only when explicitly authorized.
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Local commits are authorized by the Git commit policy above; pushes and remote sync require explicit user authorization.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->
