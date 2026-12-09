---
name: subpowers-design
description: >
  Use for visual design on a canvas: a new page, a redesign, options for a
  component or an icon, or a round of canvas comments. Runs page layout MVP →
  components → page layout finalization; every board is created, selected,
  rejected or approved, and a finished canvas holds approved boards only.
  Trigger on: "design", "redesign", "draw options", "mockup", "canvas",
  "board", "/design". The what and why of a feature, and backend design,
  route to `subpowers-spec`; building an approved design routes to
  `subpowers-plan` or `subpowers-implement`.
---

# Design

<directives>
A canvas records decisions. Every board has one state, and a finished canvas holds only approved boards. Design the page, never a component alone. Reuse primitives and icons first; announce any missing one. Production grade only (`subpowers-spec` Step 2): every board shows what would ship. Written decisions first (`subpowers-spec` Step 2): every option is checked against them before the owner sees it.
</directives>

## 1. Ground the round

* **Project workflow:** a `workflow:` file in the design index replaces §2–§6; this section and §7 still
  apply.
* **Design index:** `docs/subpowers/design/index.md`, from `../../templates/design.md`, names `covers:`,
  `primitives:` (the shared components table), `icons:` (the icons board) and `labels:` (badge text per state).
  Without one, find them and confirm once. Everything this skill writes stays under `docs/subpowers/`.
* **Always local:** each page's canvas is the file `docs/subpowers/design/<page>.html`, drawn, rendered and changed on
  disk. Never call the Artifact tool or start from a Design type for a canvas.
* **Decisions:** taste lives in `docs/subpowers/decisions/design-preferences.md` and each page's choices in
  `docs/subpowers/decisions/<page>.md`, both with `subpowers-plan` §2's frontmatter.
* **Read before drawing:** the preferences in full, the page's decisions, the canvas's boards and every open thread.
* **Check before showing:** every option against every written decision it touches (`subpowers-spec` Step 2), the
  preferences first, rule by rule, at real width. A breach goes back into the round, never to the owner. Name the
  rules checked in the message.
* **Exercise interactions before every round:** open the exact preview the owner will receive on desktop and phone.
  Select each option through its tab and check that the active tab and visible option agree. Click or tap the controls
  shown in each option and verify their visible result, including dismissal or switching back where applicable. Use
  the project's browser checks when available. Fix failures and rerun before sharing the round. If verification is
  blocked, report the blocker and keep the round out of review.
* **User first:** write who opens the page, what they want to learn and in what order; every block answers one item.
  The backend's data shape is never the starting point.
* **Grill** with `subpowers-spec` Step 2 unless a signed-off spec covers it. Its goal is the yardstick.
* **Real data** through the contract's `## Inspect`, never placeholders.
* **One subject per round:** a round works on one feature or component, and every example it previews shows that
  subject in action. An example without it is swapped for one that has it, never shown empty; when none seems to
  exist, check what the data carries before claiming so.

## 2. Canvas structure

* **One page, one canvas.** No canvas for a component; the icons board is the only shared one. Primitives are a table
  in a Markdown or CSV file, never on a canvas.
* **Areas:** the page layout (desktop and phone), approved components, and a work area with the current round beside
  the board it builds on. Sticky notes explain each round.
* **A board is a pair:** desktop and phone share one name, state and badge.
* **Never overwrite:** each iteration is a new numbered board. A new round runs across the previous one's direction.
  Only the approved page layout is edited in place, filled with each component as it is approved.

## 3. Board lifecycle

| State | Badge | Set by | On the canvas |
|-------|-------|--------|---------------|
| created | pending | drawing it | in the work area beside its base |
| selected | best, not approved | the owner picking it | the round's other boards and its unapproved base are deleted |
| rejected | none | the owner declining, or any hesitant comment | deleted in the same change |
| approved | approved | explicit approval only | moves to the approved area; rivals deleted; the page layout is filled with it |

* A pick ("go with C") selects; only explicit approval approves. Hesitation is a no.
* Before deleting a board, write what the owner liked in it into the page's decisions file.
* Delete a board only after every thread on it has a reply. The owner resolves threads.
* Two approved layouts coexist only during finalization, until one is approved.
* Every badge uses `labels:` and changes with the state.

## 4. Primitives and icons

* **Primitive:** a reusable component more than one board uses, with one target file in code; one table row per file
  (what, which canvases draw it, notes).
* **Look first:** copy an element's rendered markup from a canvas the table names (or convert its code file), and an
  icon from the icons board. Reuse it exactly with everything it depends on, and render it before showing.
* **Missing:** draw it, warn on the board that needs it (and on the icons board for an icon), and say so in chat in the
  same message. A new icon derives from the closest approved family.
* **On approval:** add the primitive's row or copy the icon to the icons board, and remove its warnings. Both hold
  approved items only.

## 5. Phases

### 5.1 Page layout MVP

Which block answers which question, its width and place on desktop and phone; no visuals or data detail. A repeated
block gets one skeleton first. 2–4 layouts, at least one unexpected. **Exit:** one approved layout pair.

### 5.2 Components

Each block gets its form unless approved as it stands. For every option write the question it answers, the unit it
judges by and why that unit is the reader's. 3–4 options on real data, at least one unexpected, each drawn alone and in
place at real width. One component is under review per round. Keep its slot, surrounding components, and input data
fixed between options for each case. List the cases the round covers before building: relevant data, states and widths.
Show the same named cases in the same order for every option. When the round covers several conditions, make each
condition visible or selectable for every option. If an option intentionally handles a case differently, show its
actual behavior for that case. If a case cannot yet be shown across the options, hold the round or remove that case
from every option and disclose the reduced scope. Before sharing, compare the rendered cases against the case list and
audit siblings: same parts, form and width; no number repeated; one signature visual per page. **Exit:** every block
approved and filled into the layout.

### 5.3 Finalization

Judge the assembled page at both widths: proportions, repeats, consistency, every state. Build interactions as working
boards. Micro-adjustments are variants; the rest are deleted. **Exit:** only approved boards, no warnings, no open
questions.

## 6. Running a round

* Keep your worklist in the session scratchpad and run the round end to end; no plan file, no "is it ready?".
* Assess a round's comments together against the page's job. A complaint is about an element's existence or job before
  its style. A liked detail is one ingredient. Apply a comment to every sibling it fits.
* Picks and approvals come from the canvas or the owner's own words, never a terminal question.
* Every round carries one approach that breaks your habits.
* Answer design questions with a board, not a paragraph.
* After approval, only tweaks that keep the idea; a new block, number, unit or view is proposed in chat first.
* Render every changed board at real width for §1's check before showing.
* An approved block updates every board that embeds its predecessor in the same change.
* A confirmed preference goes into the preferences file, a page's decisions into its decisions file.
* Every message that shows or changes a canvas carries its path.

## 7. Routing

* **Finished:** `subpowers-plan`, or `subpowers-implement` for 1-2 files; build from the boards' own markup.
* **Built:** `subpowers-check` compares side by side and on real data against the goal; a gap goes back into a round.
