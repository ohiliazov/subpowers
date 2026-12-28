---
name: autopilot-init
description: >
  Sets up a project for autopilot runs: makes the private state folder, finds and tries the project's check commands,
  and shows which sources of work can be reached. Use when the user asks to set up or initialize autopilot, or its
  setup broke. Not for: starting a run, which is the autopilot skill.
---

# Autopilot: setup

Goal: the first run can start with checks that really work, and nothing private can end up in git.

In every command below, `autopilot` stands for `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/autopilot.py"`, run from the project.
It needs Python 3.9+, git, and macOS or Linux.

1. **Make the state folder:** `autopilot init`. It is safe to run again and never deletes anything. If it stops, tell the
   user what it said.
2. **Find the checks** in `.claude/subpowers.md` if there is one, then the package manifest, `Makefile`, CI workflow and
   README: tests, types, lint, build.
3. **Try them where a run will**, in a fresh worktree without the user's installed packages or ignored files:
   `git worktree add --detach <temporary folder outside the project>`, run the commands there, then `git worktree remove --force` it. When
   one needs a first step, such as installing locked dependencies, that step becomes the first check. Never run anything
   that deploys, publishes, migrates or deletes, and never copy secrets into the worktree: name what is missing.
4. **Look at the sources of work**, reading only:
   - issues: `gh auth status` and `gh issue list --limit 1`
   - Jira: whether a connected tool can read tickets
   - plans: `docs/subpowers/plans/`, `docs/plans/`, or where the project keeps them
   - a text file such as `TODO.md` or a backlog
5. **Reply** with the checks that work, those that fail today, the sources that can be reached and what is missing. End
   with how to start: `/autopilot:autopilot <goal>`. Do not start a run.
