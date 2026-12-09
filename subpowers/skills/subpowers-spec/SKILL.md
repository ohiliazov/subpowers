---
name: subpowers-spec
description: >
  Use when a message brings a new idea, the goal is unclear, or business logic
  must be defined before any file is changed. Grills the idea in rounds of at
  most 3 yes-default questions until nothing is left open. Trigger on: a new
  idea, "grill", "design a feature", "write a spec", "define requirements".
  Produces the "what" and "why", not the "how". A question about how existing
  code works routes to `subpowers-explore` instead.
---

# Spec

<directives>
Written decisions outrank messages (Step 2). Settle the "what" and "why" before a file is touched. Leave the "how" (paths, functions, tasks) to the plan. Grill until no decision is open; never guess.
</directives>

## 1. Ground the spec

* **Read the codebase:** the models, schemas and adjacent features that matter, as spans, not whole files.
* **Read the design:** one named in `docs/subpowers/design/index.md`, linked, or attached is the spec for what it shows.
  Derive criteria from it. Every gap goes under **Additions to the design** and is settled with the user before
  sign-off.

## 2. Grill the idea

**Decisions first, on every route.** Before acting on a substantive request or follow-up, locate and read the active
decisions it touches. Start with the repo's rules files (`AGENTS.md`, `CLAUDE.md`), the contract and its referenced
rules, the project's decision index (default `docs/subpowers/decisions/`), the design index and the active plan as
applicable. Use the index to find relevant records and read those records in full. Follow the active decisions until
the owner explicitly changes them. Before presenting a result or claiming completion, check it against those decisions
and the approved goal. The completion review in `subpowers-check` records the evidence.

* **Within them:** a message they cover or leave open is carried out inside them.
* **Against one:** a message that conflicts with a decision is not carried out as written. Quote the decision, say
  where the message departs from it, and grill the change as a new idea.
* **Insisted:** when the user still wants the change, it is a new decision. Record it where the old one lives, with
  the user's words and the date, in the same change that applies it; then follow the written decision. A message is
  never followed just as it is.
* **Tone is not a decision:** urgency, anger or repetition never suspends one.

A new idea changes what something does or shows, or an agreed design, decision or rule. A direct question, a bug
report, or a clear change with a settled purpose is not one.

1. **Frontier:** ask only decisions whose prerequisites are settled.
2. **Rounds:** at most 3 questions, ranked by how much each unblocks. Wait for answers, then recompute.
3. **Approach first:** round 1, Q1 is the approach, grounded in what it changes for the people who use the product:
   a recommendation, two alternatives, and one unexpected (a different form, model or interaction). Improve a good
   idea; explain why a weak one fails and replace it. Approaches only, never extra features.
4. **"yes" accepts:** word each question so "yes" takes the recommendation; "yes" alone takes the round, "Qn: …"
   overrides one. File layouts and libraries belong to `subpowers-plan`.
5. **Facts are yours:** look them up in code and tools, never ask. Delegate wide sweeps to a sub-agent on a cheaper
   model that returns `file:line` citations; reread the load-bearing spans.
6. **Tree on disk:** keep settled answers and the open frontier in a session scratchpad file; update it after every
   answer. Nothing reaches the repository before sign-off.
7. **Unattended:** take each recommendation, mark it `assumed (unattended)`, and list it under **Assumed**.
8. **Production grade only:** every approach, alternative and fix is one that would ship to production. A shortcut
   is a stub, a fake outside tests, a hardcoded value standing in for real data, a deferred TODO, skipped error
   handling or edge cases, a disabled or skipped test, lint or type check, a workaround over the root cause, or
   temporary scaffolding left in. Never offer one and never build one unless the user's own message names it and asks
   for it; a "yes", a picked option or button, or any short reply to your question never counts. When something
   blocks the production-grade way, stop and ask.
9. **Stop** when the frontier is empty. The chosen approach's goal is the yardstick for the result.

```markdown
❓ **Q1** - **<title>**: <body, including the choices>

➡️ <recommendation>
```

## 3. Write the spec

In the chat only; a rejected spec never reaches disk.

```markdown
# <Feature Name> Spec

**Goal:** <one sentence>
**Approaches:** <chosen and why; others, one line each>
**From:** <the suggestion this answers, or omit>
**Assumed:** <unattended answers, or omit>
**Design:** <source and version and what it covers, or "none">
**Additions to the design:** <each gap and how it was settled, or omit>

**Acceptance Criteria:**

- [ ] <concrete, checkable condition>

**Data Models / State:** <every new or changed type, in full, new members marked>

**Edge cases:** <errors, empty and boundary states, and the expected behavior of each>
```

Show a changed type whole, not as a delta; for a very large type, show the new members and say how many were left
out. Draw a Mermaid flow only when the flow branches.

## 4. Sign-off

Require explicit approval. Revise in the chat until it is given.

## 5. Routing

* **Needs drawing first:** `subpowers-design`, carrying the goal.
* **Multiple files or systems:** write the spec under `## Spec` in `docs/subpowers/plans/<slug>.md` with the
  frontmatter of `subpowers-plan` §2 and §3 (`status: planned`, `current_task: null`, `next_task: null`), then route to
  `subpowers-plan`. An accepted suggestion goes in `from` and is set to `accepted`. If the contract's `## Plans` opts
  out with `dir: none`, carry the spec in the chat instead.
* **1-2 files:** write nothing; carry the criteria to `subpowers-implement`.
