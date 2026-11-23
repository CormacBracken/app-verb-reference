# Project Instructions for AI Agents

This file provides instructions and context for AI coding agents working on this project.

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


## Build & Test

_Add your build and test commands here_

```bash
# Example:
# npm install
# npm test
```

## Architecture Overview

_Add a brief overview of your project architecture_

## Conventions & Patterns

_Add your project-specific conventions here_

## Agent skills

### Issue tracker

Issues are tracked in Beads using `bd`. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the five default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

This repository uses a single-context layout. See `docs/agents/domain.md`.
