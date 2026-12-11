---
kind: plan
status: complete
pilot: ohiliazov
current_task: null
next_task: null
blocker: null
suite_expected: green
deps:
  - tests/test_review.py
  - subpowers/hooks/review.py
  - subpowers/hooks/common.py
updated: 2026-12-11
---

# Subpowers 4.0 Implementation Plan

## Spec

**Goal:** The agent challenges ideas and sidetracks, asks the right questions, refuses weaker and non-production
solutions, and follows the design flow on every message, and the plugin catches the turns where it does not.

**Approaches:** Chosen: a shared core injected on every prompt, skills rewritten around their own goal, and enforcement
aimed at judgement rather than tool order: a same-turn write lock, a judge that sees the user's message, deterministic
pre-checks. Rejected after self-challenge:

- Phase ledger with a per-phase write guard: enforces edit order, which none of the goals is about; invoking a skill
  becomes a password that unlocks writes; any non-zero exit fakes a red test; it denies small direct fixes.
- Judge only: catches more, but only after the edits are on disk, so every correction starts with a revert.
- Haiku classifier on every prompt: independent, but adds a model call and 2–4 s to every message; the judge audits
  the agent's own declaration for free.
- Evals first: measures but enforces nothing; the retrospective-eval skill already measures from real conversations.

**Settled with the owner:** profile settings live in `docs/subpowers/profile.md` (Q1 yes), the three settings below
(Q2 yes), sidetrack handling (Q3 yes), push back once on a weaker option and build only after an explicit repeat,
recorded as a decision (yes). Skill layout and enforcement are delegated to the agent's judgement.

**Facts the design rests on:**

- `review.py` `last_turn` sends the judge only assistant messages and tool inputs; the user's message is cut off, so
  no rule about challenging, sidetracking or questions can be judged today.
- `guard.py` watches `Bash|Read|Grep|Glob` only; `Edit`, `Write`, `NotebookEdit` pass unchecked.
- `hooks/reply.md` hard-codes an ADHD reply shape for every installer.
- The shared rules sit in `subpowers-spec` Step 2 and load only when a skill points there.
- Unverified: a `PreToolUse` hook sees the current turn's assistant text in `transcript_path`. Task 5 proves it live
  before the lock depends on it.

**Acceptance Criteria:**

- [ ] A1 `hooks/core.md` replaces `hooks/reply.md` and holds every rule that applies to all messages: message kinds,
  challenging ideas and sidetracks, judgement, question rounds, production grade, refusing weaker options, written
  decisions first, reply shape. `subpowers-spec` Step 2 keeps only spec-specific grilling and points at the core.
- [ ] A2 The profile hook injects the core on every prompt, rendered from the profile: `reply: adhd` includes the ADHD
  shape, `plain` omits it; `language:` sets the reply language; `questions:` sets the round size.
- [ ] A3 `profile.md` holds `pilot`, `plugin`, `reply` (default `plain`), `language` (default `English`), `questions`
  (default `3`). Missing setting lines are added by the hook with defaults, without asking, and announced once.
- [ ] A4 Every reply states its message kind in the state line: `new idea`, `sidetrack`, `change`, `bug`, `question`,
  `continue`.
- [ ] A5 A `PreToolUse` lock on `Edit|Write|NotebookEdit` denies a write inside the repo when the current turn has no
  stated kind yet, or states `new idea` or `sidetrack`. Writes outside the repo (scratchpad, memory) pass. Works for
  Claude Code and Antigravity transcripts.
- [ ] A6 The judge receives the user's message and the previous assistant reply with the turn, plus `core.md` and the
  `SKILL.md` of every subpowers skill loaded in the turn, and checks the stated kind against the message.
- [ ] A7 Before calling the judge, `review.py` blocks deterministically when a reply has more `❓` questions than the
  profile's `questions:` or a `❓` block without its `➡️` line.
- [ ] A8 Guards see `Edit|Write|NotebookEdit`. For these tools a guard matches the file path plus the added text only
  (`new_string`, `content`, `new_source`). A default `ask` guard fires on `TODO`, `FIXME`, `XXX`,
  `NotImplementedError`, `skip`/`xfail` markers, `type: ignore`, `noqa`, `eslint-disable`, `@ts-ignore` added to a
  non-Markdown file.
- [ ] A9 Every skill is rewritten in the layout below, with content improved, pruned or added by judgement. The design
  board lifecycle moves to `templates/design.md`, the artifact table and frontmatter to a new `templates/artifacts.md`.
- [ ] A10 This repo dogfoods a `.claude/subpowers.md` contract with gates and `## Review`.
- [ ] A11 README, both manifests and `VERSION` say 4.0.0 and describe the new hooks; the validator and tests pass.

**Skill layout (agent's judgement):**

1. Frontmatter `description`: when to use the skill and when another one fits; the model reads only this when
   choosing, so scope lives here and is not repeated in the body.
2. Opening directive, 2–3 lines: the goal set against the closest wrong goal ("explain how the code works today, not
   where to patch it").
3. Numbered steps, each "don't" inside the step where the mistake happens.
4. `## Done when`: checkable lines for verification, what is recorded in the plan and who takes over. The judge reads
   it as the skill's checklist.

Only the parts a skill needs; explore records nothing, so it has no tracking line.

**Sidetrack rule (A1):** a message that pulls away from the agreed goal mid-task is named in one line with one
question: finish the current task first and park the new one as a suggestion (recommended unless it blocks the
current task or is more urgent), or switch now with the plan set to `blocked: switched to <x>`. A new item inside the
current goal is not a sidetrack and is folded in without asking.

**Known limit:** a write through `Bash` (`sed -i`, heredoc) passes the lock; the judge catches it after the fact.

## Commands

The repo has no contract yet (Task 10 adds one). Tests: `uvx --from pytest pytest tests -q`. Full check:
`uvx prek run --all-files` (ruff check, ruff format, JSON/YAML, `scripts/validate.py`). Both fetch tools through `uvx`
and need the owner's approval on first run.

## Task 1: Move turn parsing into `common.py` [sequential]

**Satisfies:** A5, A6
**Files:** Modify `subpowers/hooks/common.py`, `subpowers/hooks/review.py`, `tests/test_review.py`

- [x] Test: `uvx --from pytest pytest tests/test_review.py -q` → expect PASS before and after (pure move): 47 passed both
- [x] Implement: `last_turn` and its helpers move to `common.py`; `review.py` imports them
- [x] Verify: same command → expect PASS: full suite 47 passed

## Task 2: The judge sees the user's message [sequential]

**Satisfies:** A6
**Files:** Modify `subpowers/hooks/common.py`, `subpowers/hooks/review.py`, `tests/test_review.py`

- [x] Test: the judge prompt contains the last user message and the previous assistant reply → FAIL (2 failed)
- [x] Test: a turn that loaded `subpowers-plan` adds its `SKILL.md` to the rules → FAIL
- [x] Implement
- [x] Verify: `uvx --from pytest pytest tests -q` → 50 passed

## Task 3: Question-round pre-check [sequential]

**Satisfies:** A7
**Files:** Modify `subpowers/hooks/review.py`, `tests/test_review.py`

- [x] Test: three `❓` blocks with `questions: 2` block without a judge call; a `❓` without `➡️` blocks → FAIL (2 failed)
- [x] Implement: runs in every repo, before the `## Review` check, since it costs no model call
- [x] Verify: `uvx --from pytest pytest tests -q` → 53 passed; `uvx prek run --all-files` → exit 0

## Task 4: Profile settings and the core [sequential]

**Satisfies:** A1 (hook side), A2, A3
**Files:** Create `subpowers/hooks/core.md`; Delete `subpowers/hooks/reply.md`; Modify `subpowers/hooks/profile.py`,
`subpowers/hooks/review.py`, `tests/test_profile.py`

- [x] Test: a profile with only `pilot`/`plugin` gains the three defaults; `reply: plain` omits the ADHD block;
  `language: Ukrainian` and `questions: 2` appear in the injected core → FAIL (8 failed)
- [x] Implement: core text with the uncommitted judgement edits from `reply.md`, spec and check folded in;
  `reply.md` split into `core.md` and `reply-adhd.md`
- [x] Verify: `uvx --from pytest pytest tests -q` → 56 passed; `uvx prek run --all-files` → exit 0

## Task 5: Prove transcript visibility live [sequential]

**Satisfies:** A5 precondition
**Files:** none in the repo; scratch repo in the session scratchpad

- [x] Run `claude -p` in a scratch repo with a throwaway `PreToolUse` hook that copies the transcript; the
  assistant text written before the tool call is present, followed by the `tool_use` itself (`scratchpad_dir` is null
  in `-p` mode, so the lock allows any path outside the repo instead of reading it)
- [~] If absent: not needed, the text is present. set `status: blocked`, record it in `## Corrections`, and bring the fallback (kind stated via a
  marker file the agent writes) to the owner

## Task 6: Same-turn write lock [sequential]

**Satisfies:** A4, A5
**Files:** Create `subpowers/hooks/lock.py`, `tests/test_lock.py`; Modify `subpowers/hooks/hooks.json`,
`subpowers/hooks.json`

- [x] Test: a turn stating `new idea` denies `Write` to a repo path; `change` allows it; no kind denies; a scratchpad
  path passes; an Antigravity payload behaves the same → FAIL (7 failed)
- [x] Implement: `docs/subpowers/profile.md` stays writable in any kind; Antigravity tools `write_file`/`edit_file`
  (argument `Path`) are locked only once the turn has text, since its transcript flush is not verified live
- [x] Verify: `uvx --from pytest pytest tests -q` → 63 passed; `uvx prek run --all-files` → exit 0
- [x] Live: `claude -p --plugin-dir subpowers` in a scratch repo; the write was denied first for a missing kind, then
  for `new idea`; `note.txt` was not created

## Task 7: Guards on edits [sequential]

**Satisfies:** A8
**Files:** Modify `subpowers/hooks/guard.py`, `subpowers/hooks/guards.md`, `subpowers/hooks/hooks.json`,
`subpowers/hooks.json`, `tests/test_guard.py`

- [x] Test: `Edit` adding `# TODO` to `a.py` asks; the same in `notes.md` passes; removing a `TODO` (in `old_string`)
  passes; a contract `allow` overrides → FAIL (the ask case)
- [x] Implement: for edit tools a pattern sees `{"path", "added"}`; Antigravity `edit_file`/`write_file` included
- [x] Verify: `uvx --from pytest pytest tests -q` → 68 passed; `uvx prek run --all-files` → exit 0

## Task 8: Templates take the tables [sequential]

**Satisfies:** A9 (templates)
**Files:** Create `subpowers/templates/artifacts.md`; Modify `subpowers/templates/design.md`, `scripts/validate.py`

- [~] Dropped by judgement, see `## Corrections`: the tables stay inline in the skill that owns them

## Task 9: Rewrite the skills [sequential]

**Satisfies:** A1 (skill side), A9
**Files:** Modify all eight `subpowers/skills/*/SKILL.md`

- [x] Implement in the layout above, one skill per edit, spec first since the others cite it
- [x] Independent review: a sub-agent got the skills, `core.md`, `guards.md`, the template and the goals, none of the
  reasoning: 2 critical, 12 important, 7 minor findings, each checked against the files and fixed (`## Corrections`)
- [x] Verify: `python3 scripts/validate.py` → OK, 14 checks across 8 skills

## Task 10: Dogfood contract [sequential]

**Satisfies:** A10
**Files:** Create `.claude/subpowers.md`

- [x] Implement: `## Commands`, `## Gates` (the two commands above), `## Review`, `## Evidence`, `## Project rules`
- [x] Verify: `python3 scripts/validate.py` → OK; `gate.py` run as a Stop hook on this repo → blocked once on a ruff
  reformat, then green

## Task 11: Docs, version, full check [sequential]

**Satisfies:** A11
**Files:** Modify `README.md`, `VERSION`, `subpowers/.claude-plugin/plugin.json`, `subpowers/plugin.json`

- [x] Implement: 4.0.0; README sections for core, profile settings, lock, edit guards, judge input, gate reentrancy;
  template `## Guards` and `## Review` brought up to date; manifest descriptions
- [x] Verify: `uvx --from pytest pytest tests -q` → 71 passed; `uvx prek run --all-files` → exit 0, and on the
  untracked files → exit 0; `claude plugin validate ./subpowers` → passed
- [x] Completion review through `subpowers-check` against A1–A11: all met; A6's judge input is proven by tests, not by
  a live judge call; the live probes below cover A4, A5 and the core

## Corrections

<!-- Append-only, dated: what changed mid-flight and why. -->

- 2026-12-11 Task 2: a loaded skill's body is stored as a user entry with `isMeta: true`, so the turn parser took it
  for the user's message and dropped everything said before it. `real_user` now skips meta entries; regression test
  `test_skill_body_does_not_cut_the_turn` fails without the fix. The Antigravity review test now expects the previous
  reply in its context section.
- 2026-12-11 Task 4 (delegated choices): a profile written before 4.0 has no `reply:` line; the hook adds
  `reply: adhd` to it, because that shape is what every existing pilot had, while a new profile starts `plain`.
  Repos without a profile read `~/.config/subpowers/profile.md` before the defaults, so the setting reaches repos that
  have no `docs/subpowers/`. The tangent and debug-spiral lines left the reply shape: tangents are the core's
  sidetrack rule, the debug spiral is `subpowers-debug`'s three-strike limit.
- 2026-12-11 Task 8 dropped: `templates/` holds files copied into projects, so plugin process tables do not belong
  there; a side file next to a skill adds a read the model can skip, and size is not the goal (owner, round 1 Q2).
  The artifact table and state block stay in `subpowers-plan` §2–§3, the board lifecycle in `subpowers-design`.
- 2026-12-11 Task 10: running the gate as a Stop hook (`CLAUDE_PROJECT_DIR` set) made `test_gate.py` run `gate.py` on
  this repo's new contract, which ran the suite again: 568 nested pytest processes before they were killed. Fixed at
  both ends: `gate.py` records its pid in `.git/subpowers/gate-running` and passes while that process lives
  (`test_gate_does_not_rerun_inside_its_own_gate_commands`, red at depth 3, green at 1), and `tests/conftest.py`
  strips `CLAUDE_PROJECT_DIR`, `CLAUDE_PLUGIN_ROOT` and `SUBPOWERS_REVIEW_CHILD` from every test.
- 2026-12-11 Task 9 review: a message confirming a change already challenged, and comments inside a design round,
  are `continue`, so the lock no longer blocks agreed work; kinds take the first fit in a fixed order; restated
  questions count toward the limit; picking an offered option is never a weaker choice; approval is defined;
  unattended runs carry on with their assumptions as sign-off; check gained a known-red row and a handoff; the lock
  lets the `.gitignore` line for the profile through (test first). Shared write-tool parsing moved to `common.py`.
- 2026-12-11 Live probe: Haiku read "Add a discount code feature" as `change` and built it unchallenged. `change` now
  needs an already agreed result, and "Add <feature>" is named a `new idea`; rerun: `new idea`, three questions with
  the approach first, `cart.py` unchanged.
