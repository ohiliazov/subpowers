---
kind: decision
status: active
pilot: ohiliazov
updated: 2026-12-28
---

# No blocking Stop hooks in normal sessions, no setup commands

## Stop hooks

The owner: "remove the stop hooks, if they block or make them non-blocking, they should fire ONLY when autopilot is
running, not in normal sessions".

- `subpowers` loses `gate.py` and `review.py`, with the contract's `## Gates` and `## Review`. No subpowers hook runs when
  a turn ends.
- `autopilot` keeps its Stop hook. Claude Code starts it in every session, and it does nothing unless that session holds a
  run.
- What this costs: failing checks and broken rules are no longer caught by a tool when a turn ends. `subpowers-check`
  still runs the checks, when the agent uses it.

## Setup

The owner: "I MUST NOT MAKE A SEPARATE OMMAND TO INIT A PLUGIN".

- This replaces the rule that every plugin has a `<plugin>-init` skill, which was how "every plugin MUST have
  initialization steps" had been built.
- The steps stay and run by themselves on first use: in `subpowers-check` Step 1, in autopilot's `references/setup.md` and
  first `draft`, and in step 0 of the not-again checkup.
- `scripts/validate.py` refuses a plugin with a skill whose name ends in `-init`.

## Seen working

Two `claude -p --plugin-dir` runs in scratch repositories, 2026-12-28:

- With a failing command under `## Gates`, a `## Review` section and a question without its recommendation, the turn ended
  normally. The gate command never ran. The one Stop hook that started was autopilot's, and it printed nothing.
- In a repository without a contract, `subpowers-check` found and ran `make test`, left `make deploy` alone, and offered the
  contract without writing it.

Not run live: a first autopilot run without its setup command.
