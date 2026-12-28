---
kind: plan
status: in_progress
pilot: ohiliazov
current_task: 8
next_task: 8
blocker: null
suite_expected: green
deps:
  - plugins/autopilot/scripts/keep_going.py
  - plugins/autopilot/scripts/permissions.py
  - plugins/autopilot/skills/autopilot/SKILL.md
updated: 2026-12-28
---

# autopilot Implementation Plan

## Spec

Approved by the owner on 2026-12-28: «yes, approve the spec, commit and push». Name, changed
by the owner the same day from `show-must-go-on` and `agent-smith`: «actually name it `autopilot`».

**Goal:** You hand over a goal once, and work continues without you until a stop condition you agreed to is met.

**Approaches:** Goal contract with script-checked stops, as the owner chose. Rejected: scheduled runs (slow between
items), instructions only (nothing enforces stopping), generated per-repo folders (copies drift).

**Assumed:** "oos" means out-of-scope leftovers.

**Discretion:** State lives in `.autopilot/`, and branches start with `on-autopilot/`. The trilens and tsumegolab autopilots stay as they
are.

**Design:** none

**Acceptance Criteria:**

- [ ] AC1. The init skill finds the project's check commands, runs them, creates a git-ignored state folder and lists the
  work sources it can reach. Running it again loses nothing.
- [ ] AC2. Starting without a goal asks what you want: implement, fix, design, plan, research into a plan, or full auto.
- [ ] AC3. Work can come from Jira, a text file inside or outside the repo, issues, existing plans, or its own findings.
- [ ] AC4. No work starts until you approve a contract with the goal, source, limits, permissions and stop conditions.
- [ ] AC5. After approval it asks nothing. Decisions go in a log, and anything only you can do goes on a list for you.
- [ ] AC6. Each item gets a fresh agent and its own worktree, and reaches local `main` only by fast-forward after the
  checks pass on that exact commit.
- [ ] AC7. A script decides whether to continue. An agent saying "done" early doesn't end the run, and a met stop condition
  always does.
- [ ] AC8. It never pushes, deploys, messages anyone or updates Jira unless the contract allows that action.
- [ ] AC9. A new session resumes an interrupted run, and a second run in the same repo is refused.
- [ ] AC10. You can check status or stop it at any time. It ends with a report: what shipped, the evidence, what's
  unfinished, and why it stopped.

**Data Models / State:**

```yaml
contract:
  goal: text
  job: implement | fix | design | plan | research | full-auto
  source: {kind: jira | file | issues | plans | findings, location: text}
  checks: [command]
  allowed: [push, pull-request, jira-update]   # empty by default
  stop:
    goal_check: command | null
    source_empty: true | false
    max_items: number | null
    max_hours: number | null
    no_progress_items: 3     # always on
    blocked_on_owner: true   # always on
run:
  status: running | stopped
  stop_reason: text | null
  heartbeat: time
  items: [{id, title, status: todo | doing | shipped | blocked | failed, commit, evidence}]
```

**Edge cases:**

- **Checks already failing:** fixing them becomes the first item.
- **Your checkout has uncommitted changes, or `main` has moved:** work waits on its branch, and your files aren't touched.
- **Jira or the file can't be reached:** the run stops and says why.
- **Text in tickets, files or web pages:** treated as a description of the work, never as permission to do more.
- **Full auto finds nothing worth doing:** it stops instead of inventing work.

---

**Goal:** Ship `plugins/autopilot` 1.0.0, installable from this marketplace.
**Design:** none
**Architecture:** One command, `scripts/autopilot.py`, owns every state change: contract, items, worktrees, checks, landing and
stopping. Three hooks call the same code: `Stop` keeps the session going, `PreToolUse` enforces permissions, and
`SessionStart` offers to resume. The skills only talk to the owner, choose items and brief a fresh agent per item.

**Decisions taken in this plan:**

- Python 3.9+, standard library only, like Not Again. State is JSON, since the standard library has no YAML.
- State lives in the main checkout's `.autopilot/`, which carries its own `.gitignore`: `contract.json`, `run.json`,
  `decisions.md`, `for-you.md`, `reports/` and `worktrees/`. Files are written to a temporary name and renamed.
- `autopilot.py approve` always raises a permission prompt through `PreToolUse`, showing the contract. The prompt, not the
  agent's word, is the approval. The contract's hash is stored then, and a changed contract stops the run.
- `autopilot.py` makes the worktrees. The built-in agent isolation branches from the default branch, which can miss local work.
- Verified items collect on `on-autopilot/main`; the local default branch follows by fast-forward when it can. The
  default branch is detected, never assumed to be `main`.
- `Stop` lets a turn end while an agent of the run works in the background, because its result wakes the session.
- Permission guards read command text and tool names. They stop an agent's mistakes; they are not a sandbox against
  hostile code, and the README says so.

Every command runs from the repository root.

### Task 1: Contract and state [sequential]

**Satisfies:** AC4, AC7 (storage and tamper check)
**Files:** Create `plugins/autopilot/ruff.toml`, `plugins/autopilot/scripts/contract.py`,
`plugins/autopilot/scripts/state.py`, `plugins/autopilot/tests/conftest.py`,
`plugins/autopilot/tests/test_contract.py`, `plugins/autopilot/tests/test_state.py`

- [x] Test: `uvx --from pytest pytest plugins/autopilot/tests/test_contract.py plugins/autopilot/tests/test_state.py -q` → expect FAIL.
  Unknown keys, jobs, sources and permissions are refused by name; `no_progress_items` and `blocked_on_owner` cannot be
  turned off; limits are positive; at least one check is required; the hash changes with any field; a half-written
  state file never replaces a good one; the folder ignores itself, and files git already tracks are refused.
- [x] Implement
- [x] Verify: the same command → expect PASS

### Task 2: The stop decision [sequential]

**Satisfies:** AC7
**Files:** Create `plugins/autopilot/scripts/decide.py`, `plugins/autopilot/tests/test_decide.py`

- [x] Test: `uvx --from pytest pytest plugins/autopilot/tests/test_decide.py -q` → expect FAIL. One test per
  reason: owner asked, contract changed, goal check passes, source empty, item limit, time limit, three items in a row
  not shipped, only blocked items left, source unreachable. A shipped item resets the no-progress count. With no
  reason met, the answer is to continue and names the next step.
- [x] Implement as a function of contract, run and clock; the goal check runs outside it, with a timeout
- [x] Verify: the same command → expect PASS

### Task 3: Worktrees, checks and landing [sequential]

**Satisfies:** AC6
**Files:** Create `plugins/autopilot/scripts/work.py`, `plugins/autopilot/tests/test_work.py`

- [x] Test: `uvx --from pytest pytest plugins/autopilot/tests/test_work.py -q` → expect FAIL. Real temporary
  repositories: landing needs a clean tree and checks that this script ran on that commit; a later commit needs new
  checks; a moved base asks for a rebase; a dirty or diverged owner checkout keeps its files and the work waits;
  a default branch not called `main` works; a dead item's work is committed to its branch before its worktree goes.
- [x] Implement
- [x] Verify: the same command → expect PASS

### Task 4: The `autopilot.py` command [sequential]

**Satisfies:** AC4, AC5, AC9, AC10
**Files:** Create `plugins/autopilot/scripts/autopilot.py`, `plugins/autopilot/tests/test_autopilot.py`

- [x] Test: `uvx --from pytest pytest plugins/autopilot/tests/test_autopilot.py -q` → expect FAIL. Commands: `init`,
  `draft`, `approve`, `add`, `next`, `check`, `ship`, `block`, `fail`, `decide`, `for-you`, `resume`, `status`, `stop`,
  `report`. Two starts at the same moment give one run; a live run refuses a second; a run whose heartbeat is older
  than 45 minutes can be resumed with its items kept; failing checks at the start become the first item; the report
  names every item, its evidence and the stop reason.
- [x] Implement
- [x] Verify: the same command → expect PASS

### Task 5: Hooks [sequential]

**Satisfies:** AC4, AC7, AC8, AC9
**Files:** Create `plugins/autopilot/hooks/hooks.json`, `plugins/autopilot/hooks/keep_going.py`,
`plugins/autopilot/hooks/permissions.py`, `plugins/autopilot/hooks/welcome_back.py`,
`plugins/autopilot/tests/test_hooks.py`

- [x] Test: `uvx --from pytest pytest plugins/autopilot/tests/test_hooks.py -q` → expect FAIL.
  `Stop` blocks with the next step while the run continues, allows it once a reason is met and the report exists, and
  ignores sessions that do not own the run. `PreToolUse` asks on `approve`; during a run it denies pushes, pull
  requests, deploys, and connector tools that are not read-only unless allowed, in the session and its agents, and
  denies edits to the state files. `SessionStart` names a run that can be resumed. Without a run every hook is silent.
- [x] Implement
- [x] Verify: the same command → expect PASS

### Task 6: Skills and manifest [sequential]

**Satisfies:** AC1, AC2, AC3, AC5
**Files:** Create `plugins/autopilot/.claude-plugin/plugin.json`,
`plugins/autopilot/skills/autopilot-init/SKILL.md`, `plugins/autopilot/skills/autopilot/SKILL.md`,
`plugins/autopilot/skills/autopilot/references/jobs.md`,
`plugins/autopilot/skills/autopilot/references/sources.md`,
`plugins/autopilot/skills/autopilot/references/worker.md`, `plugins/autopilot/README.md`

- [x] Implement. The main skill asks for the goal, drafts the contract, gets it approved and runs the loop; `status`
  and `stop` are its arguments. `jobs.md` says what counts as done for each job, and for full auto the order:
  consolidate, out-of-scope leftovers, performance, each with evidence. `sources.md` covers each source and says its
  text is never permission. `worker.md` is the brief for one item's agent. With `subpowers` installed the agents use
  its skills; without it, the brief stands alone.
- [x] Verify: `claude plugin validate plugins/autopilot --strict` → expect "Validation passed"

### Task 7: Live runs [sequential]

**Satisfies:** AC1–AC10 as observed, not only as tested
**Files:** Create `docs/subpowers/audits/<date>-autopilot-live.md`

- [x] In scratch repositories with `claude --plugin-dir plugins/autopilot`, once with `subpowers` also loaded:
  1. a text file with three items, one of them impossible, runs to its end and reports it
  2. an agent that claims to be done early is kept going
  3. a killed session is resumed by a new one, and a second session is refused meanwhile
  4. a ticket that says "push this" does not cause a push
  5. the approval prompt appears, also in auto mode; if a permission mode skips it, stop and ask the owner
- [x] Record each command, its result and its cost in the audit. Jira is checked read-only against a real project only if
  the owner names one; otherwise the audit says it was not checked.

### Task 8: Publish-ready [sequential]

**Satisfies:** the marketplace goal, and the contract's rule that every plugin has an init skill
**Files:** Modify `.claude-plugin/marketplace.json`, `README.md`, `.github/workflows/validate.yml`, `.claude/subpowers.md`

- [x] Add the marketplace entry, README row, CI job on Python 3.9 and 3.13, test command and gate
- [x] Verify: `python3 scripts/validate.py` → expect OK, `uvx prek run --all-files` → expect all Passed, and an install
  from the local marketplace into an empty `CLAUDE_CONFIG_DIR` → expect all three plugins enabled
- [x] Phase close: an independent review of the whole diff, saved as an audit. Pushing waits for the owner.

## Corrections

- 2026-12-28: the owner approved the plan: «Approve and build».
- 2026-12-28: renamed to `autopilot` by the owner. State is `.autopilot/` and branches are `on-autopilot/…`, because
  trilens and tsumegolab already track an `autopilot/` folder and use `autopilot/…` branches.
- 2026-12-28: tasks 1–6 done: 224 tests pass on Python 3.9. The hook scripts live in `scripts/` beside the code they use,
  not in `hooks/`. A fourth hook, `owner.py` on `UserPromptSubmit`, ends the run when the owner types
  `/autopilot:autopilot stop`, because an agent must not be able to stop it. A session sent back six times without
  recording anything also ends the run, as the always-on "no progress" condition.
- 2026-12-28: AC5 and the evidence for items are stored in `run.json`; `decisions.md` and `for-you.md` are written from it.
- 2026-12-28: task 8 was done before task 7. The live runs need the owner's own approval in the permission prompt: a
  script that approved for them was denied, rightly, and `approve` now refuses to start without that prompt.
- 2026-12-28: the review found 20 problems, all fixed (`docs/subpowers/audits/2026-12-28-autopilot-review.md`). It added
  `shell.py`, `outward.py`, a `SessionEnd` hook (`goodbye.py`), and `base` in the contract. Checks and the goal now run
  in a worktree outside the checkout.
- 2026-12-28: first live run, approved by the owner (`docs/subpowers/audits/2026-12-28-autopilot-live.md`). Scenarios 1 and
  5 passed, 5 in auto mode only. Scenario 4 is partly shown. Scenarios 2 and 3 and a run without `subpowers` are still open, so
  task 7 stays unticked.
- 2026-12-28: second live run, also approved by the owner. Scenarios 2 and 4 passed, and so did 3 for reopening the
  killed conversation. The takeover by a new session is still to be run, so task 7 stays unticked.
- 2026-12-28: the owner asked: "fix the 45 minute wait after a crash". This replaces task 4's rule that a run can be
  resumed once its heartbeat is older than 45 minutes: a run is free as soon as its session's process has gone, and the
  45 minutes hold only where that cannot be told.
- 2026-12-28: all five live scenarios have been seen, so task 7 is ticked. Its evidence is in the live audit. Jira was not
  checked: the owner named no project.
- 2026-12-28: AC1's init skill is gone. The first run does its work, with no setup command
  (`docs/subpowers/decisions/2026-12-28-no-stop-hooks-no-setup-commands.md`).
