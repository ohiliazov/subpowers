---
name: subpowers-design
description: >
  Use for visual design on a canvas: a new page, a redesign, options for a
  component or an icon, or a round of canvas comments. Runs page layout MVP,
  then components, then page finalization; every approval is Locked with the
  owner's words and never reopens without them, and a finished canvas holds
  approved boards only. Not for: the what and why of a feature or backend
  design (`subpowers-spec`), building an approved design (`subpowers-plan` or
  `subpowers-implement`).
  Trigger on: "design", "redesign", "draw options", "mockup", "canvas",
  "board", "/design".
---

# Design

<directives>
Goal: an approved page whose every block answers a question its reader has, drawn on real data from reused primitives, with the decisions behind it written down. Not a component admired in isolation, not options that differ only in decoration, and not the backend's data shape put on screen. Every approval is Locked in writing and changes only by the owner's word, and a finished canvas holds only approved boards.
</directives>

## 1. Ground the round

1. **Find the setup.** Designs live in `.subpowers/design/` and decisions about them in `.subpowers/decisions/`. A
   project that already keeps them in `docs/subpowers/` goes on doing so, and the paths below then start there. The
   design index `design/index.md` (from `../../templates/design.md`) names
   `covers:`, `primitives:` (the shared components table) and `icons:` (the icons board); without one, find them and
   confirm once. A `workflow:` file in the index replaces §2–§5; this section and §6 still apply.
2. **Stay local.** Each page's canvas is the file `design/<page>.html`, drawn, rendered and changed on
   disk. Never call the Artifact tool or start from a Design type for a canvas.
3. **Read before drawing:** `decisions/design-preferences.md` in full, the page's `decisions/<page>.md`, the canvas's
   boards and every open thread.
4. **Start from the reader.** Write who opens the page, what they want to learn and in what order; every block answers
   one item. The agreed goal of the work is the yardstick; without one, grill under the core rules first.
5. **Use real data** through the contract's `## Inspect`, never placeholders.
6. **Keep one subject per round.** A round works on one feature or component, and every example it previews shows
   that subject in action. An example without it is swapped for one that has it, never shown empty; before claiming
   none exists, check what the data carries.

## 2. Canvas structure

* **One page, one canvas.** No canvas for a component; the icons board is the only shared one. Primitives are a table
  in a Markdown or CSV file, never on a canvas.
* **Areas:** the page layout (desktop and phone), approved components, and a work area with the current round beside
  the board it builds on. Sticky notes explain each round.
* **A board is a pair:** desktop and phone share one name.
* **Never overwrite:** each iteration is a new numbered board, and a new round runs beside the previous one. Only the
  approved page layout is edited in place, filled with each component as it is approved.

## 3. Decisions

The page's decisions file holds three sections:

* **Locked:** what the owner approved, each entry with their words and the date. Only their explicit approval adds
  one; a pick or hesitation does not. Only their word changes or removes one: no edit, tool, question or complaint
  reopens it.
* **Deferred:** ideas raised and parked, not acted on until the owner brings one back.
* **Discretion:** choices you made yourself and why, such as a tweak that keeps a Locked board's form or numbers that
  move with real data.

On the canvas, where a board sits is its state:

* A new board is drawn in the work area beside its base.
* A pick ("go with C") keeps that board and deletes the round's other boards; a no or a hesitant comment deletes it.
* An approved board moves to the approved area, its rivals are deleted, and the page layout is filled with it.
* Before deleting a board, write what the owner liked in it into the decisions file.
* Delete a board only after every thread on it has a reply. The owner resolves threads.
* Two approved layouts coexist only during finalization, until one is approved.

## 4. Primitives and icons

* **Primitive:** a reusable component more than one board uses, with one target file in code; one table row per file
  (what, which canvases draw it, notes).
* **Look first:** copy an element's rendered markup from a canvas the table names (or convert its code file), and an
  icon from the icons board. Reuse it exactly with everything it depends on, and render it before showing.
* **Missing:** draw it, warn on the board that needs it (and on the icons board for an icon), and say so in the chat in
  the same message. A new icon derives from the closest approved family.
* **On approval:** add the primitive's row or copy the icon to the icons board, and remove its warnings. Both hold
  approved items only.

## 5. Phases

### 5.1 Page layout MVP

Which block answers which question, its width and place on desktop and phone; no visuals or data detail. A repeated
block gets one skeleton first. 2–4 layouts, at least one unexpected. **Exit:** one approved layout pair.

### 5.2 Components

Each block gets its form unless approved as it stands. For every option, write the question it answers, the unit it
judges by and why that unit is the reader's. 3–4 options on real data, at least one unexpected, each drawn alone and
in place at real width. One component is under review per round.

* **Fair comparison:** keep the slot, the surrounding components and the input data fixed between options. List the
  cases the round covers before building (data, states, widths) and show the same named cases in the same order for
  every option; when the round covers several conditions, make each visible or selectable for every option. An option
  that handles a case differently shows its actual behaviour for that case. A case that cannot yet be shown for every
  option is held back or removed from all of them, and the reduced scope is said.
* **Sibling audit before sharing:** the rendered cases match the case list; siblings share parts, form and width; no
  number repeats; one signature visual per page.

**Exit:** every block approved and filled into the layout.

### 5.3 Finalization

Judge the assembled page at both widths: proportions, repeats, consistency, every state. Build interactions as working
boards. Micro-adjustments are variants; the rest are deleted. **Exit:** only approved boards, no warnings, no open
questions.

## 6. Running a round

1. **Keep a worklist** in the session scratchpad and run the round end to end; no plan file, no "is it ready?".
2. **Read the comments together** against the page's job. A complaint is about an element's existence or job before
   its style; a liked detail is one ingredient. Apply a comment to every sibling it fits.
3. **Break a habit:** every round carries one approach that breaks your habits. Answer a design question with a
   board, not a paragraph.
4. **Check before showing.** Hold every option against every written decision it touches, the preferences first, rule
   by rule, at real width; a breach goes back into the round, never to the owner. Name the rules checked in the
   message.
5. **Exercise the interactions** in the exact preview the owner will receive, on desktop and phone: select each
   option through its tab and confirm the active tab and the visible option agree; click or tap every control shown
   and verify its visible result, including dismissing or switching back. Use the project's browser checks when
   available. Fix failures and rerun; when verification is blocked, report the blocker and keep the round out of
   review.
6. **Take picks and approvals** from the canvas or the owner's own words; never ask for one as a ❓ question.
7. **After approval,** a tweak that keeps a Locked board's form is Discretion, recorded there; a new block, number,
   unit or view is proposed in the chat first, and nothing Locked changes until the owner agrees. An approved block
   updates every board that embeds its predecessor in the same change.
8. **Record** a confirmed preference in the preferences file and a page's decisions in its decisions file's Locked,
   Deferred or Discretion section. Every message that shows or changes a canvas carries its path.

## Done when

- Each phase ends at its exit: one approved layout pair, every block approved and filled in, then a canvas of approved
  boards only, with no warnings and no open questions.
- Every board shown was rendered at real width, checked against the written decisions and exercised as in §6.
- Preferences and page decisions are written down before any board carrying them was deleted.
- A finished design is built with `subpowers-implement`, or `subpowers-plan` for more than 1-2 files, from the boards'
  own markup; once built, `subpowers-check` compares it side by side and on real data against the goal, and a gap goes
  back into a round.
