---
name: subpowers-check
description: >
  Use before saying work is done, complete, fixed or ready, and
  automatically once a plan's last task is ticked. Runs the real commands and
  holds the result against the agreed goal. Finds the repo's commands and
  sets up its contract the first time. Trigger on: "done", "complete",
  "finished", "should work", "ready for review", "set up subpowers", or
  before any PR.
---

# Check

<directives>
Goal: evidence that the agreed goal is met: the commands run, their output read, each criterion checked against the built result. Not green commands alone: a passing suite on something that misses the goal is not done. Not "should work", "passed earlier" or "all boxes are ticked": each is a reason to run the command.
</directives>

## Steps

1. **Take the commands from the contract.** When `.claude/subpowers.md` exists, its `## Commands`, `## Inspect` and
   `## Evidence` are binding and run verbatim. A contract command that no longer matches the repo is fixed in the
   contract in the same pass, never routed around. When the contract is missing, set the repo up now, as part of this
   work; there is no separate setup command to send the user to:
   - Find the commands in the package manifest, `Makefile` or `justfile`, CI workflow and README. Prefer the project's
     own entry point to a raw command.
   - Run each one and read its result. Run only checks: never a command that deploys, publishes, migrates, deletes or
     installs. One that fails because the project is red is still right; one that does not exist is left out.
   - Show the commands and offer once to write them to `.claude/subpowers.md`, built from
     `../../templates/subpowers.md`, resolved from this skill's directory: only the sections that apply, no
     placeholders, nothing the owner wrote replaced. Their yes also confirms the commands as evidence. After a no,
     confirm just the commands and go on without the file.
2. **Bound the output.** Redirect each command to a scratch file outside the repo, then print its exit status and last
   40 lines; open more only for a failure. Never pipe into `tail`: the pipe hides the exit status.
3. **Check state directly** through the terminal (`## Inspect`, HTTP calls, datastore queries); use a browser only
   for rendering claims.
4. **Meet the evidence bar** for every claim the reply will make, always with the full suite, never a partial run:

| Claim               | Required evidence                                                                    |
|:--------------------|:-------------------------------------------------------------------------------------|
| "Tests pass"        | Zero failures across the entire suite.                                               |
| "No type errors"    | `typecheck` exits clean.                                                             |
| "Bug is fixed"      | The reproducing test now passes.                                                     |
| "Feature works"     | New tests pass and the full suite is clean.                                          |
| "Matches design"    | Side by side with the design at its own widths; every difference fixed or approved.  |
| "Ready for review"  | Tests, typechecks, linters and builds all pass.                                      |
| "Plan complete"     | Same as above; ticked boxes are not evidence.                                        |
| "Slice is green"    | With `suite_expected: red`: the slice's tests pass and every full-suite failure is a known-red one. |
| "Meets the goal"    | The built result on real data reassessed against the spec's Goal; the user approves. |
| "Follows decisions" | Every written decision the change touches, checked rule by rule against the result.  |

5. **Review completion against the goal.** Start from the approved goal, or the requested outcome when there is no
   spec. For each acceptance criterion, cite the observed result or mark it unmet or unverified. A recommendation is
   reviewed against the user's real task: say what was observed, which benefit is still a hypothesis, and whether the
   evidence changes the recommendation. Opening a comparison proves access to it; claiming it improves a decision
   needs a person using it to choose their next action. A full-suite claim is never made from a known-red slice.

## Done when

- Every claim in the reply has its evidence from this session, with numbers.
- A required outcome still missing keeps the task open, even when every command passes.
- In a plan, ticked boxes carry the numbers (`- [x] Run tests: 35 passed; full suite 1037 passed`, not
  `- [x] Run tests: passed`); a fully verified plan gets `status: complete` and `next_task: null` and is archived as
  `subpowers-plan` §4 says.
- Handed off: a plan task back to `subpowers-plan` for the next task, a failure to `subpowers-debug`, a finished
  result to the user with its evidence.
- Commit and push are left to the owner unless they ask for them. In Codex desktop, hand off through the built-in Git
  controls with the intended file scope and a suggested commit message.
