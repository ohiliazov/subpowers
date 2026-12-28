# Autopilot

Hand over a goal once. Autopilot works on it item by item, lands only what passes your checks, and goes on until a stop
condition you agreed to is met.

## Install

```bash
claude plugin marketplace add ohiliazov/subpowers
```

```bash
claude plugin install autopilot@subpowers
```

It needs Python 3.9 or newer, git, and macOS or Linux. There is nothing to set up: the first run finds your checks, tries them,
and makes its own folder, which git ignores.

## Use

| Type | What happens |
|---|---|
| `/autopilot:autopilot <goal>` | Asks what is missing, shows you one contract, and starts when you approve it |
| `/autopilot:autopilot status` | Shows where the run is |
| `/autopilot:autopilot resume` | Takes over a run whose session ended |
| `/autopilot:autopilot stop` | Ends the run, keeps unfinished work on its branch, and writes the report |

Work can come from your backlog or the plan under way, Jira, issues, a text file in or outside the repository, existing
plans, or its own findings. The job can be implementing, fixing, designing, planning, research that ends in a plan, or full
auto.

### Your backlog and the plan under way

`.subpowers/backlog.md` holds the features you have in mind, one bullet each. `.subpowers/active.md` holds the plan under
way, with its tasks under `## Tasks`. The [subpowers](../../subpowers) plugin writes the same two files, and you can also
keep them by hand. Git ignores the folder.

| Work comes from | When an item ships |
|---|---|
| `backlog` | its bullet is deleted |
| `active` | its task is ticked; after the last one the plan moves to the run's reports, and its feature leaves the backlog |

A run that plans keeps each plan in `.subpowers/plans/` and names it under its bullet. It commits plans only when your
project says where they go: `dir:` under `## Plans` in `.claude/subpowers.md`, or a rule in `AGENTS.md`.

## What you agree to

The contract holds the goal, the source, the checks, what may leave your computer, and when to stop:

- a command passes, no work is left, a number of items, or a number of hours
- always: three items in a row without a result (you can change the number), no item getting any further, or everything
  left waits for you

You approve it in a permission prompt. After that it asks nothing. It logs its decisions and lists what only you can do.

## What it does to your repository

- Each item gets a fresh agent and its own worktree in `.autopilot/`, which git ignores.
- Your checks run on the exact commit, in a fresh worktree outside your checkout. If they pass, it goes to the branch `on-autopilot/main`, and your local default
  branch follows by fast-forward.
- Your uncommitted files are never touched. If they are in the way, or you are rebasing or bisecting that branch, the work
  waits, and the report says how to take it.
- If you remove or rewrite commits it landed, they do not come back. They stay on a branch `on-autopilot/removed/…` until
  you delete it.
- Unfinished work stays on a branch starting with `on-autopilot/`. Files that git ignores go with an item's worktree, and
  the report names them.

## Limits

- **It runs while its Claude Code session is open.** If the session ends, or a usage limit stops it, the run waits. The next
  session in that project offers to resume it. That also holds after a crash. Only when autopilot cannot
  tell whether the other session still exists, as with one on another machine or in a container, does the run count as
  interrupted after 45 minutes without a sign of life.
- **The permission hook is not a sandbox.** It denies pushes, deploys, messages and connector writes that the contract
  does not allow, by reading commands and tool names. It does not look at what your scripts do, or at what is clicked in
  a browser. That stops an agent's mistakes, not hostile code. For untrusted code, run Claude Code in a sandbox and with
  accounts that can do little.
- **Your own permission rules still apply.** A prompt nobody answers stops the run until you do.
- **Limits are checked between steps**, so an item that is under way may go past the hours you set.

## Check a change

From the repository root:

```bash
uvx --from pytest --with pytest-xdist pytest plugins/autopilot/tests -q -n auto
```
