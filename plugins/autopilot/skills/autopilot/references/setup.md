# Getting to know the project

Do this yourself before the contract is drafted. It writes nothing in the project. Autopilot needs Python 3.9+, git, and
macOS or Linux.

## The checks

1. Take them from `.claude/subpowers.md` if there is one, then the package manifest, `Makefile`, CI workflow and README:
   tests, types, lint, build.
2. Try them where a run will, in a fresh worktree without the owner's installed packages or ignored files:
   `git worktree add --detach <temporary folder outside the project>`, run the commands there, then
   `git worktree remove --force` it.
3. When one needs a first step, such as installing locked dependencies, that step becomes the first check.
4. Never run anything that deploys, publishes, migrates or deletes, and never copy secrets into the worktree. Tell the owner
   what is missing.

A check that fails today is still right: say so, and the run starts by fixing it.

## The sources of work

Look at the one the request names. Without one, see which can be reached, reading only:

- the owner's own lists: `.subpowers/active.md`, the plan under way, and `.subpowers/backlog.md`, in the main checkout. A
  plan must say `Status: approved` before a run can work through it
- issues: `gh auth status` and `gh issue list --limit 1`
- Jira: whether a connected tool can read tickets
- plans: `docs/subpowers/plans/`, `docs/plans/`, or where the project keeps them
- a text file such as `TODO.md` or a backlog
