---
name: subpowers-implement
description: >
  Use ONLY for small, precise changes (1-2 files, purpose already clear).
  A new idea, ambiguity or larger scope routes to `subpowers-spec` or
  `subpowers-plan`. Unexplained behavior routes to `subpowers-debug`.
  Read-only discovery routes to `subpowers-explore`. Trigger on: "add",
  "build", "implement", "fix", "change", "refactor", "update".
---

# Implement

<directives>
Small, localized changes only. No architecture here. Production grade only and written decisions first (`subpowers-spec` Step 2).
</directives>

## 1. Scope check

* **Plan:** if the work belongs to one, enter at its `next_task`, reading it as `subpowers-plan` §2 says. Do not
  re-verify completed work.
* **Design:** if one covers what you touch, read that part and build exactly what it shows, changing only what binds
  it to real data. A gap, conflict or unbuildable part is a question for the user; record the answer in the plan's
  `## Corrections`.
* **Route:** a new idea, however small, is grilled with `subpowers-spec` Step 2 first. An unclear goal routes to
  `subpowers-spec`; more than 1-2 files to `subpowers-plan`. Otherwise go to Step 2.

## 2. TDD cycle

Match the project's test framework and fixtures.

* **RED:** the smallest test for the new behavior. Run `test-one` with `subpowers-check` §2's bounded output; it fails
  for the right reason.
* **GREEN:** the least production-grade code that passes; neighbors stay green.
* **REFACTOR:** clean names, remove duplication, stay green.
* **Known-red:** with `suite_expected: red`, keep only your slice green; the full suite is green before the phase
  closes.

## 3. Self-review

* **Decisions:** the result against every written decision it touches, rule by rule (`subpowers-spec` Step 2); the
  message never stands in for them.
* **Correctness:** edge cases (null, zero, negative, overflow), awaited async, no injection.
* **Simplicity:** one job per function, no dead code, no abstraction used in fewer than 2 places.
* **Duplication:** search the codebase, not just the diff. Inside the diff, remove it. Reaching outside the diff, file
  a suggestion (`subpowers-plan` §2) with the locations, what they share and the proposed extraction. Do not fix it
  unasked.
* **Production grade:** no shortcut (`subpowers-spec` Step 2) in the diff; one met in code you touch is replaced.
  Outside the diff, file a suggestion with its location and the production-grade replacement. Do not fix it unasked.
* **Design fidelity:** compare the rendered result with the design side by side; every difference is fixed or
  approved.
* **Consistency:** apply the contract's `## Project rules`, reading every section it references in full. An adjacent,
  equally applicable spot left untouched is a fresh bug.
* **Out-of-band:** announce anything `## Reindex / regeneration triggers` requires.

Your own pass catches checklist items, not judgment. When the change turns on judgment (a new abstraction, a
refactor, consistency across files), dispatch a sub-agent with `git diff HEAD` and the contract's `## Project rules`
with the sections it references pasted in, and none of your reasoning. Require findings ranked Critical / Important /
Minor. Save the report as an audit (`subpowers-plan` §2), fix what is in scope before Step 4, and file the rest as
suggestions.

## 4. Final verification

Run `subpowers-check`'s commands for real, read the output, fix what you introduced. Not done until the terminal says
so.
