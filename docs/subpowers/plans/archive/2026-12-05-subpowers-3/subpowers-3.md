---
kind: plan
status: complete
pilot: ohiliazov
current_task: null
next_task: null
blocker: null
suite_expected: green
deps:
  - subpowers/hooks/gate.py
  - subpowers/hooks/review.py
  - subpowers/hooks/guard.py
updated: 2026-12-05
---

# Subpowers 3.0 Implementation Plan

## Spec

**Goal:** Every artifact lives under `docs/subpowers/`, records who piloted it, review findings become suggestions the
owner decides on separately from plans, skills are shorter, and hooks fire only when there is something to check.

**Approaches:** Chosen: typed folders with shared frontmatter. Considered: flat ledger folder; relocate files only;
suggestion as a plan with `status: suggested`.

**Acceptance Criteria:**

- [ ] A1 Skills write only under `docs/subpowers/`: `plans/` (+ `plans/archive/`), `suggestions/`, `decisions/`, `audits/`.
- [ ] A2 Layout is fixed; `## Plans` keeps only the `dir: none` opt-out, `dir:`/`archive:` paths are no longer configurable.
- [ ] A3 Every artifact starts with `kind`, `status`, `pilot`, `updated`; plans keep their extra state fields.
- [ ] A4 `decisions/` holds design's preferences file and each page's decisions record (`decisions/<page>.md`), replacing the contract paths.
- [ ] A5 `audits/` holds implement's escalation and plan's phase-close review reports; out-of-task findings from them become suggestions.
- [ ] A6 A `UserPromptSubmit` hook checks `docs/subpowers/profile.md`; until it exists it tells the agent to ask for a name, handle or email first, write `pilot: <value>`, and gitignore the file.
- [ ] A7 One file per suggestion, `suggestions/YYYY-MM-DD-<slug>.md`, `status: open | accepted | rejected`.
- [ ] A8 Suggestions are written by implement's out-of-diff duplication, review out-of-task findings, plan's phase-close review.
- [ ] A9 Never actioned without the owner's yes; accepted → spec → plan/implement with `from: <file>`; rejected kept with its reason.
- [ ] A10 The review judge runs only when the tree fingerprint changed since the last review.
- [ ] A11 Guard PreToolUse/PostToolUse hooks get matcher `Bash|Read|Grep|Glob`.
- [ ] A12 Gate and review state live in `.git/subpowers/`.
- [ ] A13 Removed: whole-plan Read deny guard, Codex model line, shape/substance split and its log.
- [ ] A14 Kept: `.env` guards, unattended `assumed` mode, debug's three-strike limit.
- [ ] A15 Skill text cut from ~7,300 to ~4,400 words; `~/CLAUDE.md` untouched.
- [ ] A16 Version 3.0.0 in `VERSION`, `plugin.json`; README and template match the new layout.
- [ ] A17 `scripts/validate.py`, the pytest suite and `uvx prek run --all-files` green; each hook change test-first.

**Data Models / State:**

```yaml
---
kind: plan | suggestion | decision | audit
status: <per kind>             # plan: planned|in_progress|blocked|complete; suggestion: open|accepted|rejected
pilot: <from docs/subpowers/profile.md>
updated: YYYY-MM-DD
from: <artifact path>          # NEW, optional: the suggestion this came from
---
```

**Edge cases:** no git repo → every hook exits 0. Unattended run with no profile → `pilot: unknown (unattended)`,
listed under **Assumed**. Leftover `.claude/.gate-*` files are ignored; release notes say delete them.

**Flow:** straight line: finding → suggestion file → owner yes → spec → plan/implement.

---

**Goal:** Ship subpowers 3.0.0 as specced above.
**Design:** none
**Architecture:** Hooks share one `common.py` (repo root, contract section, tree fingerprint, state dir under
`.git/subpowers/`). A new `profile.py` handles `UserPromptSubmit`. Skills define the artifact layout once in
`subpowers-plan` §Artifacts and cite it elsewhere, the way the state block is cited today.
**Tech Stack:** Python 3 stdlib hooks, pytest via uvx, prek.

Commands: test-one `uvx --with pytest pytest <file> -q`; suite `uvx --with pytest pytest tests -q`;
check `uvx prek run --all-files` (git add new files first).

---

### Task 1: Shared hook core, state in `.git/subpowers/` [sequential]

**Satisfies:** A12
**Files:** Create `subpowers/hooks/common.py`; Modify `gate.py`, `review.py`, `guard.py`, `tests/test_gate.py`

- [x] Test: gate stamp lands in `.git/subpowers/gate-green`, not `.claude/` — `uvx --with pytest pytest tests/test_gate.py -q` → expect FAIL
- [x] Extract `repo_root`, `section`, `fingerprint`, `state_dir` into `common.py`; gate/review/guard import it
- [x] Verify: `uvx --with pytest pytest tests -q` → 30 passed

### Task 2: Review fires only on a changed tree, shape split removed [sequential]

**Satisfies:** A10, A13
**Files:** Modify `subpowers/hooks/review.py`, `tests/test_review.py`

- [x] Test: second stop on an unchanged tree does not call the judge — `uvx --with pytest pytest tests/test_review.py -q` → expect FAIL
- [x] Record reviewed fingerprint in `.git/subpowers/review-seen`; skip when equal; drop `kind`, `log_shape`, shape tests
- [x] Verify: `uvx --with pytest pytest tests -q` → 29 passed (3 shape tests removed, 2 added)

### Task 3: Guard paths fixed, whole-plan deny removed, matchers [sequential]

**Satisfies:** A2, A11, A13, A14
**Files:** Modify `subpowers/hooks/guard.py`, `guards.md`, `hooks.json`, `tests/test_guard.py`

- [x] Test: archive guard asks for `docs/subpowers/plans/archive/x` with no `## Plans` section; `dir: none` turns it off — `uvx --with pytest pytest tests/test_guard.py -q` → expect FAIL
- [x] Fix `{plans}`/`{archive}` to `docs/subpowers/plans`; drop whole-plan deny; add `"matcher": "Bash|Read|Grep|Glob"` to both guard hooks
- [x] Verify: `uvx --with pytest pytest tests -q` → 31 passed

### Task 4: Profile hook [sequential]

**Satisfies:** A6
**Files:** Create `subpowers/hooks/profile.py`, `tests/test_profile.py`; Modify `hooks.json`

- [x] Test: missing profile → `additionalContext` asking for name/handle/email; present → no output; no repo → exit 0 — `uvx --with pytest pytest tests/test_profile.py -q` → expect FAIL
- [x] Implement `profile.py`; register under `UserPromptSubmit`
- [x] Verify: `uvx --with pytest pytest tests -q` → 34 passed

### Task 5: Artifact layout and suggestions flow in skills [sequential]

**Satisfies:** A1, A3, A4, A5, A7, A8, A9
**Files:** Modify `subpowers/skills/subpowers-plan/SKILL.md`, `subpowers-spec`, `subpowers-implement`, `subpowers-design`, `subpowers-check`

- [x] Plan §Artifacts: layout, shared frontmatter, suggestion lifecycle, `pilot` from profile (defined once)
- [x] Implement/plan review steps write `audits/` and `suggestions/`; design defaults `preferences`/`decisions` into `decisions/`
- [x] Verify: `python3 scripts/validate.py` → 14 checks passed

### Task 6: Condense skills [sequential]

**Satisfies:** A13, A14, A15
**Files:** Modify all `subpowers/skills/*/SKILL.md`

- [x] Remove Codex line; cut repetition and rationale prose; keep `.env` guard mentions, `assumed` mode, three strikes
- [x] Verify: `wc -w subpowers/skills/*/SKILL.md` total 4,237 words (from 7,286); `python3 scripts/validate.py` → 14 checks passed

### Task 7: Template, README, validator, version [sequential]

**Satisfies:** A2, A4, A16
**Files:** Modify `subpowers/templates/subpowers.md`, `README.md`, `scripts/validate.py`, `VERSION`, `subpowers/.claude-plugin/plugin.json`

- [x] Template `## Plans` → `dir: none` opt-out only; `## Design` drops `preferences:`/`decisions:`; `## Review`/`## Gates` text drops shape log and `.claude/.gate-*`
- [x] README: layout, suggestions, profile hook, quieter hooks, 3.0.0 migration note; validator follows the template
- [x] Verify: `python3 scripts/validate.py` → 14 checks passed

### Task 8: Full check [sequential]

**Satisfies:** A17
**Files:** none

- [x] `uvx --with pytest pytest tests -q` → 36 passed
- [x] `git add -N <new files> && uvx prek run --all-files` → all 10 hooks passed
- [x] Phase-close review sub-agent on `git diff`; findings outside scope 15 findings: 8 fixed, 7 filed as suggestions (`docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md`)

## Corrections

<!-- Append-only log of mid-flight course corrections -->

- 2026-12-05: review.py moved onto `common.py` in Task 2 instead of Task 1, since Task 2 rewrote it anyway.
- 2026-12-05: the matcher makes a contract guard on any other tool inert (no current contract has one: all target `Bash`), so guard.py names such guards in its once-per-session warning.
- 2026-12-05: Tasks 5 and 6 done in one pass per skill; profile hook narrowed to repos with a contract or `docs/subpowers/` after the phase-close review.
