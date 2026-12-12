---
name: subpowers-spec
description: >
  Use when a new idea needs a written spec: the goal is fuzzy, acceptance
  criteria are missing, or business logic must be fixed before any file
  changes. Grilling itself happens on every message under the core rules;
  this skill turns the settled answers into a signed-off spec. Not for: how
  existing code works (`subpowers-explore`), drawing a page
  (`subpowers-design`), file-by-file tasks (`subpowers-plan`). Trigger on:
  "spec", "grill", "define requirements", "requirements for a feature".
---

# Spec

<directives>
Goal: a signed-off statement of what will be true and why, with criteria a command or a person can check. Not the how: files, functions and tasks belong to the plan. Not the user's first wording written down: the spec records the idea after it was challenged.
</directives>

## Steps

1. **Ground it.** Read the models, schemas and neighbouring features the idea touches, as spans, and the written
   decisions it touches (core rules). A design named in `docs/subpowers/design/index.md`, linked or attached is the
   spec for what it shows: derive criteria from it and list every gap under **Additions to the design**.
2. **Find the real outcome.** Name who uses the result, what they are trying to do, and an observation that would show
   the change helps them. A requested solution is not the goal: "add a filter" is a solution, "find last week's
   failed runs in seconds" is a goal. When no such observation exists, the idea is not ready; say so.
3. **Grill** under the core rules until no decision is open. Keep the settled answers and the open frontier in a
   session scratchpad file, updated after every answer; nothing reaches the repository before sign-off. Look facts up
   instead of asking; send wide sweeps to a sub-agent on a cheaper model that returns `file:line` citations, and
   reread the load-bearing spans yourself. File layouts and libraries are questions for `subpowers-plan`.
4. **Write the spec in the chat** with the template below. Each criterion names something observable (a command's
   result, a state, a screen), never "works well". Show every new or changed type whole; for a very large type, the
   new members and how many were left out. Draw a Mermaid flow only when the flow branches. The observation from step
   2 becomes a criterion or an open hypothesis.
5. **Get sign-off** in the user's own message. Revise in the chat until it is given; approval of something else is
   not approval of the spec.

```markdown
# <Feature Name> Spec

**Goal:** <one sentence: who gains what>
**Approaches:** <chosen and why; the others, one line each>
**From:** <the suggestion this answers, or omit>
**Assumed:** <answers taken unattended, or omit>
**Deferred:** <ideas parked during grilling, or omit>
**Discretion:** <choices made without asking, and why, or omit>
**Design:** <source, version and what it covers, or "none">
**Additions to the design:** <each gap and how it was settled, or omit>

**Acceptance Criteria:**

- [ ] <observable, checkable condition>

**Data Models / State:** <every new or changed type, in full, new members marked>

**Edge cases:** <errors, empty and boundary states, and the expected behavior of each>
```

## Done when

- Every criterion is checkable, traces to the goal, and says nothing about implementation.
- No decision is open; unattended answers are listed under **Assumed**.
- The user approved the spec.
- Handed off:
  - Needs drawing first: `subpowers-design`, carrying the goal.
  - Several files or systems: the spec is written under `## Spec` in `docs/subpowers/plans/<slug>.md` with the
    frontmatter of `subpowers-plan` §2 and §3 (`status: planned`, `current_task: null`, `next_task: null`); an
    accepted suggestion goes in `from` and is set to `accepted`; then `subpowers-plan`. When the contract's `## Plans`
    says `dir: none`, the spec stays in the chat.
  - 1-2 files: nothing is written; the criteria go to `subpowers-implement`.
