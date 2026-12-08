---
name: subpowers-plan
description: >
  Use for multi-file or multi-system changes, once a clear spec exists.
  Produces a task-broken-down plan in docs/subpowers/plans/ and gets approval
  before code moves. Also defines where every subpowers artifact lives.
  Trigger on: "plan this out", "write a plan", "how would you approach". If
  the scope is 1-2 files, route to `subpowers-implement`. For read-only
  discovery, route to `subpowers-explore`.
---

# Plan

<directives>
Turn the spec into a file-by-file plan before code moves. The plan is the source of truth and the handoff a session without context resumes from. Production grade only (`subpowers-spec` Step 2): no task plans a shortcut. Written decisions first (`subpowers-spec` Step 2): no task departs from one.
</directives>

## 1. Preconditions

* **A spec exists.** Missing or ambiguous acceptance criteria route to `subpowers-spec`.
* **Scope:** work that collapses to 1-2 files routes to `subpowers-implement`.
* **Read first:** the real files, interfaces and callers (relevant spans, not whole files), and any design the spec
  or `docs/subpowers/design/index.md` names. Point at the design; never paraphrase it.
* **Written decisions** the spec touches are read in full; a task never departs from one (`subpowers-spec` Step 2).
* **Open decisions** are grilled in `subpowers-spec` Step 2 rounds.

## 2. Artifacts

Every file a subpowers skill writes lives under `docs/subpowers/`. This section is the one definition; other skills
cite it.

| Folder | Holds | `status` values |
|--------|-------|-----------------|
| `plans/` | specs and plans; finished ones move to `plans/archive/YYYY-MM-DD-<slug>/` | `planned`, `in_progress`, `blocked`, `complete` |
| `suggestions/` | one improvement per file, `YYYY-MM-DD-<slug>.md` | `open`, `accepted`, `rejected` |
| `decisions/` | design preferences and each page's decisions record | `active`, `superseded` |
| `audits/` | review reports: implement's escalation, plan's phase close | `recorded` |
| `design/` | `index.md` and local page canvases, one `<page>.html` each | — |

Every artifact opens with this frontmatter; plans add §3's fields.

```yaml
---
kind: plan | suggestion | decision | audit
status: <from the table>
pilot: <the value in docs/subpowers/profile.md>
from: <path of the suggestion this came from>   # optional
updated: YYYY-MM-DD
---
```

* **Pilot:** `docs/subpowers/profile.md` is git-ignored and holds `pilot: <value>`, who drives the
  agent; artifacts copy `<value>`. Without it, ask for a name, handle or email first, then write and git-ignore it,
  even in a read-only skill. Unattended, write `unknown (unattended)` and list it under the spec's **Assumed**.
* **Suggestions:** filed for duplication reaching outside a diff, review findings outside the task, and phase-close
  findings. Body: what, where (`file:line`), why, proposed change. Never act on one without the user's yes. Accepted:
  route it through `subpowers-spec`; the resulting plan or change carries its path in `from`. Rejected: keep the file
  with the reason, and do not raise it again.
* **Opt-out:** the contract's `## Plans` with `dir: none` forbids plan files; the plan stays in the chat and handoff
  persistence is off. Other folders are unaffected.
* **Find, don't browse:** pick a plan with one grep over state blocks (`grep -l '^status: in_progress'
  docs/subpowers/plans/*.md`). Read its outline first (the contract's `doc-outline`, or `grep -n '^#'`), then only the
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
* `[ ]` pending · `[x]` done · `[~]` deferred by a decision, reason inline. An item merely waiting on task order stays
  `[ ]`. Never action a `[~]` item without asking.
* `next_task` is authoritative; never infer position from the first `[ ]`.

## 4. Write the plan

Write `docs/subpowers/plans/<slug>.md` once; if `subpowers-spec` created it, append below `## Spec`, never overwrite.
In the chat give the path and a compact outline (task names, tags, files), not the text again.

* Every task cites the acceptance criteria it satisfies.
* Tag each task `[independent]` (shares zero files and runtime state with any other) or `[sequential]`; unsure means
  `[sequential]`.
* Exact, runnable commands: the contract's `test-one` with the real test path, never a placeholder.
* A design goes in the header (source and version) and on each task that builds part of it; that task re-reads the
  part first and compares side by side last. Anything the design lacks is a question before approval.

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

## 5. Sign-off

Present the plan and require explicit approval before code moves. If rejected, revise the file and ask again.

## 6. Resume

1. Read the frontmatter, then the outline (§2).
2. Read `## Spec` and `## Corrections`: settled decisions, and where the prose was overtaken.
3. Read only the `next_task` section. Do not re-verify `[x]` items unless a failure implicates them.
4. `status: blocked`: re-check the condition. If it holds, report it and stop. Only the user naming the blocker lifts
   it; "continue" does not.
5. No active plan and no open request: report that and ask what is next. Never pick self-chosen work.

## 7. Execute

* **Sequential tasks:** inline, through `subpowers-implement` Step 2. Tick boxes and update frontmatter in the same
  edit.
* **Independent tasks:** sub-agents, only when each repays a cold start; tasks sharing a file run sequentially.
  Send the task section, `suite_expected`, `deps`, the relevant `## Spec`/`## Corrections` entries, the design part and
  the exact commands. Require touched files, the command run, its exit status and at most 40 lines of output. The
  sub-agent never edits the plan. Review its diff, not its report, against the contract's `## Project rules` and the
  sections it references.
* **Phase close:** one sub-agent reviews the phase's `git diff` against the contract's `## Project rules` with the
  sections it references pasted in, and none of your reasoning. Save its report as an audit (§2); fix what is in scope,
  file the rest as suggestions (§2).
* **Design disagreement:** stop and ask, naming the gap and options. Log the answer in `## Corrections`.
* **Approach breaks down:** halt, set `status: blocked` with a `blocker`, log the reslice in `## Corrections`, report.

## 8. Archive

When `status: complete`, `next_task: null` and `subpowers-check`'s evidence bar is met, move the plan file to `docs/subpowers/plans/archive/YYYY-MM-DD-<slug>/`, dated by archival.
