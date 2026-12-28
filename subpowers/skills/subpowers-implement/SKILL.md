---
name: subpowers-implement
description: >
  Use for a small, precise change (1-2 files) whose purpose is settled: a
  `change`, a bug with a known cause, or the next task of an approved plan.
  Not for: a new idea (grill it under the core rules, then
  `subpowers-spec`), an unclear goal (`subpowers-spec`), more than 1-2 files
  (`subpowers-plan`), an unexplained failure (`subpowers-debug`), read-only
  questions (`subpowers-explore`). Trigger on: "add", "build", "implement",
  "fix", "change", "refactor", "update".
---

# Implement

<directives>
Goal: the smallest production-grade change that makes the agreed criteria true, proven by a test that failed first. Not the diff the user described when a better one exists (core rule on weaker options). Not green tests on a result that misses the goal.
</directives>

## Steps

1. **Locate the work.** In a plan, enter at `next_task` as `subpowers-plan` §5 says and do not re-verify `[x]` items.
   When a design covers what you touch, read that part and build exactly what it shows, changing only what binds it
   to real data; a gap, conflict or unbuildable part is a question, and its answer goes in the plan's
   `## Corrections`.
2. **Check the size.** More than 1-2 files goes to `subpowers-plan`, an unclear goal to `subpowers-spec`, unexplained
   behaviour to `subpowers-debug`.
3. **Red.** Write the smallest test for the new behaviour in the project's framework and fixtures, and run the
   contract's `test-one` (without a contract, `subpowers-check` finds it first) with `subpowers-check`'s bounded output. It must fail for the reason the change addresses;
   an import error, a missing fixture or a typo is not red, so fix the test first.
4. **Green.** Write the minimum code, at production grade, that passes: no stub, no hardcoded expected value, no special
   case for the test's input. Neighbouring tests stay green.
5. **Refactor.** Clean names, remove duplication, one job per function, still green. With `suite_expected: red`,
   only your slice must be green; the full suite is green before the phase closes.
6. **Review your own diff.**
   - Every written decision it touches, rule by rule; the message never stands in for them.
   - Edge cases: null, zero, negative, empty, overflow; awaited async; injection.
   - Simplicity: no dead code, no abstraction used in fewer than 2 places.
   - Duplication across the codebase, not just the diff: removed inside the diff; outside it, a suggestion
     (`subpowers-plan` §2) with the locations, what they share and the proposed extraction, not fixed unasked.
   - Shortcuts (core rules): none in the diff; one met in code you touch is replaced; one outside the diff becomes a
     suggestion.
   - The contract's `## Project rules`, with every section it references read in full. An adjacent, equally
     applicable spot left untouched is a fresh bug.
   - A design, compared side by side with the rendered result; every difference fixed or approved.
   - Anything `## Reindex / regeneration triggers` requires, announced.
7. **Get an independent review** when the change turns on judgement (a new abstraction, a refactor, consistency
   across files). A sub-agent gets `git diff HEAD` and the contract's `## Project rules` with the sections it
   references pasted in, and none of your reasoning; it ranks findings Critical, Important, Minor. Save the report as
   an audit (`subpowers-plan` §2), check each finding against the diff yourself, fix what is in scope and file the
   rest as suggestions.

## Done when

- The test failed first for the right reason and passes now, and `subpowers-check` has run the real commands with
  their output read.
- Every acceptance criterion has its evidence; the result meets the goal, not only the tests.
- In a plan: boxes are ticked with numbers and the state block is updated in the same edit (`subpowers-plan` §3).
- Handed off to the next plan task, or reported to the user with the evidence. Commit only when asked.
