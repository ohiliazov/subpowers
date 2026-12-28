---
name: subpowers-spec
description: >
  Use when the goal of a new idea is fuzzy, nobody can say when it is done, or
  business logic must be fixed before any file changes. Grilling itself
  happens on every message under the core rules; this skill turns the settled
  answers into a goal with criteria. Not for: how
  existing code works (`subpowers-explore`), drawing a page
  (`subpowers-design`), file-by-file tasks (`subpowers-plan`). Trigger on:
  "spec", "grill", "define requirements", "requirements for a feature".
---

# Spec

<directives>
Goal: an agreed statement of what will be true and why, with criteria a command or a person can check. Not the how: files, functions and tasks belong to the plan. Not the user's first wording written down: the spec records the idea after it was challenged.
</directives>

## Steps

1. **Ground it.** Read the models, schemas and neighbouring features the idea touches, as spans, and the written
   decisions it touches (core rules). A design named in the design index, linked or attached is the
   spec for what it shows: derive criteria from it and ask about every gap.
2. **Find the real outcome.** Name who uses the result, what they are trying to do, and an observation that would show
   the change helps them. A requested solution is not the goal: "add a filter" is a solution, "find last week's
   failed runs in seconds" is a goal. When no such observation exists, the idea is not ready; say so.
3. **Grill** under the core rules until no decision is open. Look facts up instead of asking; send wide sweeps to a
   sub-agent on a cheaper model that returns `file:line` citations, and reread the load-bearing spans yourself. File
   layouts and libraries are not questions for the owner.
4. **Write it down once, by size:**
   - 1-2 files: the goal and its criteria in the chat, a few lines. Nothing is written to disk.
   - Larger: the top of `.subpowers/active.md`, in the format of `subpowers-plan` §2. Add the tasks in the same pass, so
     the user approves goal and tasks together, once.
   - Not to be built now: the bullet in the backlog, with what was settled on indented lines below it.
5. **Make every criterion observable:** a command's result, a state, a screen; never "works well". Cover errors, empty
   and boundary states. Show a new or changed type whole when the user has to judge it. The observation from step 2
   becomes a criterion or is named as an open hypothesis.
6. **Get the user's approval** in their own message, and revise until it is given. Approval of something else does not
   count.

## Done when

- Every criterion can be checked, traces to the goal, and says nothing about implementation.
- No decision is open. Answers taken unattended, choices made without asking and ideas put off are listed in a line each.
- The user approved it, and the work goes on without asking for the same thing twice.
