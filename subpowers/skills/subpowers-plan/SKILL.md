---
name: subpowers-plan
description: >
  Use for multi-file or multi-system changes once a signed-off spec exists:
  writes a task-by-task plan in docs/subpowers/plans/, gets approval before
  code moves, and runs and resumes it. Also defines where every subpowers
  artifact lives and the plan state block. Not for: 1-2 file changes
  (`subpowers-implement`), unsettled goals (`subpowers-spec`), read-only
  questions (`subpowers-explore`). Trigger on: "plan this out", "write a
  plan", "how would you approach", "continue the plan".
---

# Plan

<directives>
Goal: a file-by-file plan that a session with no context can resume and execute, approved before code moves. Not a restatement of the spec, not a to-do list without commands, and never a reason to start coding before approval. The plan is the source of truth for what happens next.
</directives>

## 1. Write the plan

1. **Check the preconditions.** A signed-off spec exists; missing or vague criteria go back to `subpowers-spec`. Work
   that collapses to 1-2 files goes to `subpowers-implement`. Open decisions are grilled under the core rules first.
2. **Read before writing.** The real files, interfaces and callers, as spans; the design the spec or
   `docs/subpowers/design/index.md` names, pointed at and never paraphrased; every written decision the spec touches,
   in full. No task departs from a decision or plans a shortcut.
3. **Write `docs/subpowers/plans/<slug>.md` once.** When `subpowers-spec` created the file, append below `## Spec` and
   never overwrite it. The chat gets the path and a compact outline (task names, tags, files), not the text again.
4. **Make every task executable.**
   - It cites the acceptance criteria it satisfies.
   - It is tagged `[independent]` (shares no file and no runtime state with any other task) or `[sequential]`;
     unsure means `[sequential]`.
   - Its commands run as written: the contract's `test-one` with the real test path, never a placeholder.
   - A task that builds part of a design re-reads that part first and compares side by side last; anything the
     design lacks is a question before approval.
5. **Get sign-off** in the user's own message before code moves. A rejected plan is revised in the file and presented
   again.

```markdown
# <Feature Name> Implementation Plan

## Spec

<!-- Only when subpowers-spec created this file: the signed-off spec, verbatim. -->

**Goal:** <one sentence>
**Design:** <source and version, or "none">
**Architecture:** <2-3 sentences>

### Task 1: <Name> [independent | sequential]

**Satisfies:** <spec items>
**Files:** Create `path`, Modify `path`

- [ ] Test: `<exact command>` → expect FAIL
- [ ] Implement
- [ ] Verify: `<exact command>` → expect PASS

## Corrections

<!-- Append-only, dated: what changed mid-flight and why. -->
```

## 2. Artifacts

Every file a subpowers skill writes lives under `docs/subpowers/`. This section is the one definition; other skills
cite it.

| Folder | Holds | `status` values |
|--------|-------|-----------------|
| `plans/` | specs and plans; finished ones move to `plans/archive/YYYY-MM-DD-<slug>/` | `planned`, `in_progress`, `blocked`, `complete` |
| `suggestions/` | one improvement per file, `YYYY-MM-DD-<slug>.md` | `open`, `accepted`, `rejected` |
| `decisions/` | design preferences, each page's decisions record, decisions the owner made against advice | `active`, `superseded` |
| `audits/` | review reports: implement's escalation, plan's phase close, retrospective evals | `recorded` |
| `design/` | `index.md` and local page canvases, one `<page>.html` each | — |

Every artifact opens with this frontmatter; plans add §3's fields.

```yaml
---
kind: plan | suggestion | decision | audit
status: <from the table>
pilot: <the pilot line of docs/subpowers/profile.md>
from: <path of the suggestion this came from>   # optional
updated: YYYY-MM-DD
---
```

* **Pilot:** `docs/subpowers/profile.md` is git-ignored; the profile hook keeps it. Artifacts copy its pilot value.
* **Suggestions** come from duplication reaching outside a diff, review findings outside the task, phase-close
  findings and parked sidetracks. Body: what, where (`file:line`), why, the proposed change. Never acted on without
  the user's yes. Accepted: 1-2 files with a settled purpose go to `subpowers-implement`, anything larger through
  `subpowers-spec`; the resulting work carries its path in `from`.
  Rejected: kept with the reason and not raised again.
* **Opt-out:** the contract's `## Plans` with `dir: none` forbids plan files; the plan stays in the chat and resuming
  from disk is off. Other folders are unaffected.
* **Find, don't browse:** pick a plan with one grep over state blocks (`grep -l '^status: in_progress'
  docs/subpowers/plans/*.md`), read its outline first (the contract's `doc-outline`, or `grep -n '^#'`), then only the
  sections you need (`doc-section`, or a line range).
* **The archive is closed:** never list, grep or open it unless the user asks about archived work.

## 3. State block

Plans extend §2's frontmatter. It is the resume contract: parse it, trust it, update it exactly.

```yaml
current_task: <task id>       # or [<ids>] for parallel; null if idle
next_task: <task id>          # the authority on what happens next
blocker: <one sentence>       # or null
suite_expected: green | red   # red = known-red mid-slice, not a regression
deps:                         # files current_task + next_task touch
  - path/to/file
```

* Write only the four plan `status` values; any other word breaks the grep.
* No counters that restate the checkboxes.
* `[ ]` pending · `[x]` done, with the evidence · `[~]` deferred or dropped by a decision, reason inline. An item merely
  waiting on task order stays `[ ]`. Never action a `[~]` item without asking.
* `next_task` is authoritative; never infer position from the first `[ ]`.

## 4. Execute

1. **Sequential tasks** run inline through `subpowers-implement`. Tick boxes and update the state block in the same
   edit.
2. **Independent tasks** go to sub-agents only when each repays a cold start; tasks sharing a file run sequentially.
   Send the task section, `suite_expected`, `deps`, the relevant `## Spec` and `## Corrections` entries, the design
   part and the exact commands. Require the touched files, the command run, its exit status and at most 40 lines of
   output. A sub-agent never edits the plan. Its report is not evidence: review its diff against the contract's
   `## Project rules` and the sections it references, and rerun its checks.
3. **Phase close:** one sub-agent reviews the phase's `git diff` against the contract's `## Project rules` with the
   sections it references pasted in, and none of your reasoning. Save its report as an audit (§2); fix what is in
   scope, file the rest as suggestions.
4. **Disagreement with the design:** stop and ask, naming the gap and the options; log the answer in `## Corrections`.
5. **The approach breaks down:** set `status: blocked` with a `blocker`, log the reslice in `## Corrections`, and
   report.
6. **Archive** once `status: complete`, `next_task: null` and `subpowers-check`'s evidence bar is met: move the file to
   `docs/subpowers/plans/archive/YYYY-MM-DD-<slug>/`, dated by archival.

## 5. Resume

1. Read the frontmatter, then the outline (§2).
2. Read `## Spec` and `## Corrections`: the settled decisions, and where the prose was overtaken.
3. Read only the `next_task` section. Do not re-verify `[x]` items unless a failure implicates them.
4. On `status: blocked`, re-check the condition. If it holds, report it and stop: only the user naming the blocker
   lifts it, and "continue" does not.
5. With no active plan and no open request, report that and ask what is next. Never pick self-chosen work.

## Done when

- The plan was approved before any code moved, and every task names its criteria, files and runnable commands.
- The state block matches reality after every edit: `current_task`, `next_task`, ticked boxes with evidence.
- Mid-flight changes are in `## Corrections`, dated.
- The last task hands off to `subpowers-check`; a complete plan is archived.
