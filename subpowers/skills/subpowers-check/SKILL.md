---
name: subpowers-check
description: >
  Use before claiming any task is complete, and automatically once a plan's
  tasks are finished. Runs tests, typechecks, and builds to gather concrete
  evidence. Trigger on: "done", "complete", "finished", "should work", or
  before any PR.
---

# Check

<directives>
Run the command, read the output, then make the claim. "Should work" is not verification. Written decisions first (`subpowers-spec` Step 2): a result that breaks one is not done.
</directives>

## 1. Project contract

1. **Present:** `.claude/subpowers.md`'s `## Commands`, `## Inspect` and `## Evidence` are binding; run them verbatim.
2. **Absent:** find commands in CI, Makefiles and manifests, state them, and get approval before trusting the output.
   Offer once to create the contract from `../../templates/subpowers.md`, resolved from this skill's directory.
3. **Stale:** a contract command that no longer matches the repo is fixed in the contract in the same pass, never
   routed around.

## 2. Direct checks

Confirm state through the terminal (`## Inspect`, HTTP calls, datastore queries); use a browser only for rendering
claims.

**Bounded output:** redirect each command to a scratch file outside the repo, then print its exit status and last 40
lines. Open more only for failures. Never pipe into `tail`; the pipe hides the exit status.

## 3. Evidence required

The full suite, never a partial run.

| Claim              | Required evidence                                                                 |
|:-------------------|:----------------------------------------------------------------------------------|
| "Tests pass"       | Zero failures across the entire suite.                                            |
| "No type errors"   | `typecheck` exits clean.                                                          |
| "Bug is fixed"     | The reproducing test now passes.                                                  |
| "Feature works"    | New tests pass and the full suite is clean.                                       |
| "Matches design"   | Side by side with the design at its own widths; every difference fixed or approved. |
| "Ready for review" | Tests, typechecks, linters and builds all pass.                                   |
| "Plan complete"    | Same as above; ticked boxes are not evidence.                                     |
| "Meets the goal"   | Built result on real data reassessed against the spec's Goal; the user approves. |
| "Follows decisions" | Every written decision the change touches, checked rule by rule against the built result. |

Start the completion review with the approved goal, or the requested outcome for a task without a spec. For each
acceptance criterion, cite the observed result or mark it unmet or unverified. Keep the task open when a required
outcome is still missing, even if the commands pass.

## 4. Evidence in the plan

Write the numbers into the plan's ticked boxes: `- [x] Run tests: 35 passed; full suite 1037 passed`, not
`- [x] Run tests: passed`. When the whole plan is verified, set `status: complete` and `next_task: null`.

## 5. Stop conditions

"Should work", "probably fine", "passed earlier", "the typecheck passed so the build is fine", "all boxes are checked":
each is a hard stop. Run the command.

Leave commit and push to the owner by default. In Codex desktop, hand off through the built-in Git controls and give
the owner the intended file scope and a suggested commit message when useful. Execute either operation only when the
owner explicitly asks for it.
