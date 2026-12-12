---
kind: plan
status: blocked
pilot: ohiliazov
current_task: null
next_task: 4
blocker: needs design sessions run on 4.1.0 to evaluate
suite_expected: green
deps:
  - subpowers/skills/subpowers-design/SKILL.md
  - subpowers/templates/design.md
  - subpowers/skills/subpowers-spec/SKILL.md
updated: 2026-12-12
---

# Locked Decisions and One-Pass Grilling Implementation Plan

## Spec

**Goal:** The owner settles each decision once: nothing they approved comes back without their word, and grilling ends
on their yes.

**Approaches:** Chosen: GSD-style locked decisions plus one-pass grilling, because it removes every mechanism that can
reopen an item and every extra confirmation step. Rejected: a drift flag (keeps the hashing machinery); porting GSD's
whole cycle (bigger, reshapes spec and plan); drafting instead of asking (the owner reviews a page instead of
answering, recommendations get buried).

**Design:** none

**Acceptance Criteria:**

- [ ] `core.md` grilling asks only decisions that change what the user gets, each with its ➡️ recommendation; choices
  Claude makes itself go under Discretion; the user's yes writes the answers into Locked, with no separate summary step.
- [ ] `core.md`: during grilling, a refinement of the idea joins the open questions; a separate idea goes to Deferred
  without a new round.
- [ ] `core.md` keeps the ❓/➡️ format, the `{{questions}}` limit, Round 1 Q1 as the approach and restating open
  questions in full; the review hook's round check passes on the same replies as before.
- [ ] `core.md` Written decisions first: a Locked decision changes only by the owner's word; no tool, hash or file edit
  reopens one.
- [ ] `subpowers-design` §3: the board lifecycle table, badges and `labels:` are gone; each page's decisions file has
  Locked, Deferred and Discretion; the owner's approval adds a Locked entry with their words; the canvas holds Locked
  boards plus the current round.
- [ ] `subpowers-design`: a change that keeps a Locked board's form (numbers moving with data included) is Discretion;
  a new block, number, unit or view is proposed first; Done when no longer mentions badges.
- [ ] `templates/design.md` drops `labels:`; the spec template gains `**Deferred:**` and `**Discretion:**`.
- [ ] `README.md` core-rules bullet, design row and design index row match; an upgrade note says existing approved
  entries count as Locked, no rewrite needed.
- [ ] `~/CLAUDE.md` §2 "Grill new ideas" matches the new ending (yes locks, no summary step).
- [ ] `VERSION` and both `plugin.json` at `4.1.0`; `uvx prek run --all-files` and the pytest suite green.
- [ ] Open hypothesis: a retrospective eval of design sessions run after 4.1.0 finds no Locked item reopened without
  the owner's word.

**Data Models / State:** each page's `docs/subpowers/decisions/<page>.md`:

```markdown
## Locked
- <item>: <what it fixes> (owner, YYYY-MM-DD: «their words»)

## Deferred
- <idea> (raised YYYY-MM-DD)

## Discretion
- <choice Claude made>: <why>
```

**Edge cases:** an existing decisions file without these sections: its approved entries count as Locked, and the next
round adds the sections. A question or a complaint about a Locked item is not the owner's word to reopen it. More
decisions than `{{questions}}`: the next batch follows in the same pass, answered ones not restated.

Out of scope: trilens's `local-design-review.md` approval section and `scripts/design_review.py`, in their own session.

**Architecture:** Prose-only change to the core rules, the design and spec skills, the design template and the README;
no hook code changes, so the existing round check in `review.py` keeps enforcing the question format.

### Task 1: Core rules [sequential]

**Satisfies:** criteria 1–4
**Files:** Modify `subpowers/hooks/core.md`, `subpowers/hooks/review.py`, `tests/test_review.py`, `tests/test_profile.py`

- [x] Implement; the round check's messages now say "message", pinned in `tests/test_review.py` (red first), and `tests/test_profile.py` pins the new "per message" wording
- [x] Verify: `uvx --from pytest pytest tests -q` → 71 passed

### Task 2: Design skill, design template, spec template [sequential]

**Satisfies:** criteria 5–7
**Files:** Modify `subpowers/skills/subpowers-design/SKILL.md`, `subpowers/templates/design.md`,
`subpowers/skills/subpowers-spec/SKILL.md`

- [x] Implement
- [x] Verify: `uvx prek run --all-files` → all hooks Passed

### Task 3: README, user CLAUDE.md, version [sequential]

**Satisfies:** criteria 8–10
**Files:** Modify `README.md`, `~/CLAUDE.md`, `VERSION`, `subpowers/.claude-plugin/plugin.json`,
`subpowers/plugin.json`

- [x] Implement; `~/CLAUDE.md` also points at the core rules instead of `subpowers-spec` Step 2
- [x] Verify: `uvx prek run --all-files` → all hooks Passed; `uvx --from pytest pytest tests -q` → 71 passed

### Task 4: Retrospective eval [sequential]

**Satisfies:** criterion 11
**Files:** Create `docs/subpowers/audits/<date>-locked-decisions-eval.md`

- [ ] Run `subpowers-retrospective-eval` on design sessions run after 4.1.0 is installed
- [ ] Verify: no Locked item reopened without the owner's word

## Corrections

- 2026-12-12: the owner said "yes, implement" to the spec, taken as approval to write and run this plan in one go.
- 2026-12-12: Task 1 also rewords the review hook's round-check messages and the profile tests' pinned phrase from "round" to "message".
