# Subpowers

A workflow for coding agents that refuses to skip steps: **explore → spec → design → plan →
implement → debug → check**. One rule per skill, one backlog, one plan at a time, and a hard line between "I think this works"
and "I ran the command and read the output".

Installable as a Claude Code plugin marketplace, so it follows you across machines and projects instead of living in one
repo's `.claude/skills/`.

## Install

```bash
claude plugin marketplace add ohiliazov/subpowers
claude plugin install subpowers@subpowers
```

Install at **user scope** to get the skills in every project.

## Plugins in This Marketplace

| Plugin | What it does |
|:-------|:-------------|
| [`subpowers`](subpowers) | The workflow this README describes. |
| [`not-again`](plugins/not-again) | Finds what your agent keeps getting wrong, from its own past sessions. |
| [`garmin`](plugins/garmin/README.md) | Read Garmin Connect data in Codex or Claude Code. [Install and connect](plugins/garmin/README.md#first-use). |
| [`autopilot`](plugins/autopilot) | Works on a goal without you, item by item, until a stop condition you approved is met. |

```bash
claude plugin install not-again@subpowers
claude plugin install autopilot@subpowers
```

No plugin has a setup command: each one sets a project up the first time you use it there. `scripts/validate.py`
refuses a plugin with a separate one.

To add a plugin, put it in `plugins/<name>/` and append an entry to
[`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json). Its `source` is that folder, or a GitHub repo
(`{"source": "github", "repo": "owner/name"}`) for code that has to stay private.

## The Skills

| Skill                 | The Rule                                                   | Invoke when...                                                           |
|:----------------------|:-----------------------------------------------------------|:-------------------------------------------------------------------------|
| `subpowers-explore`   | Read-only. No writes, no code changes.                     | You need to know "how X works" without triggering code changes or plans. |
| `subpowers-spec`      | Decisions first; grill new ideas; lock the *what*.         | The goal of an idea, or when it is done, is still fuzzy.                 |
| `subpowers-design`    | Page first; approvals Locked; finish with approved only.   | A page or component needs drawing, or a canvas has comments to answer.    |
| `subpowers-plan`      | One short plan, approved once, deleted when it is done.    | The change spans several files, or you want the next backlog feature.    |
| `subpowers-implement` | Red → green → refactor, then review.                       | 1–2 files, purpose already clear.                                        |
| `subpowers-debug`     | Expose the root cause before changing code. 3-strike limit. | A test fails or behavior is wrong and you don't know why.                |
| `subpowers-check`     | Run the command, read the output, *then* make the claim.   | Before saying "done" — and automatically after a plan's last task.       |

## The Core Rules

What holds on every message lives in one file, [`hooks/core.md`](subpowers/hooks/core.md), which the profile hook adds to
every prompt, in any folder, whether or not a skill is loaded. Each skill adds only the steps of its own phase.

* **Message kind:** every message is classified (`sidetrack`, `new idea`, `bug`, `change`, `question`, `continue`, first
  fit wins) and the kind opens the reply's state line, e.g. `change · login fix · task 2 of 4 · token refresh works`.
* **Challenge first:** a `new idea` is grilled in one pass of yes-default questions, the first being the approach (a
  recommendation, two alternatives, one unexpected). Only decisions that change what you get are asked; your answers
  are Locked as given, the agent's own choices are listed under Discretion, and a separate idea raised meanwhile is
  Deferred. A `sidetrack` is named in one line with one question: finish first and put it in the backlog, or switch
  now.
* **Judgement:** the agent works out who uses the result and what they are trying to do, tests the premise against the
  strongest alternative, and says when it disagrees. Facts it looks up; decisions it asks; delegated choices it makes.
* **Written decisions first:** rules files, the contract, the recorded decisions, the design index and the plan
  outrank your latest message. A conflicting message is quoted against the decision and grilled; urgency never
  suspends one. A Locked decision changes only by your word: no edit, tool or complaint reopens it.
* **Production grade only, weaker options refused once:** shortcuts (stubs, fakes outside tests, hardcoded stand-ins,
  deferred TODOs, skipped checks, workarounds) are never offered. When your own message asks for something weaker, the
  agent says once what is better and what it costs, builds it only when you repeat the request in your own words, and
  records that as a dated decision.

They cross-reference each other deliberately to prevent AI scope-creep. The plan format lives only in
`subpowers-plan`; the evidence bar lives only in `subpowers-check`; a project's own conventions live only in that
project's contract (below).

There is deliberately no separate review skill. Independence in review comes from **context isolation**, not from which
file the instructions live in — an author reviewing their own work agrees with themselves whether the checklist sits in
a skill of its own or inline. So mechanical checks run inline (`implement` §3), and anything turning on judgment is
dispatched to a sub-agent that receives the diff and the project rules and none of the author's reasoning.

## The Project Contract

The skills dictate the process. Your repo dictates the commands. The seam between them is one file: **
`.claude/subpowers.md`** in the project root.

The first time a skill needs a command in a repo without a contract, `subpowers-check` finds your commands, runs them and
offers to write the contract. To write it by hand,
copy [the template](subpowers/templates/subpowers.md), fill in what applies and delete the rest:

| Section                              | How the skills use it                                                                                          |
|:-------------------------------------|:----------------------------------------------------------------------------------------------------------------|
| `## Commands`                        | `test`, `test-one`, `typecheck`, `lint`, `build` — run verbatim by Check, Implement, and Debug. |
| `## Guards`                          | Tool calls the PreToolUse hook denies, puts to the user or allows, ahead of the plugin's default guards.         |
| `## Inspect`                         | Direct read-only state checks, strictly preferred over guessing or clicking through a UI.                       |
| `## Plans`                           | `dir:` names a folder where finished plans are committed. Without it plans stay out of git.                     |
| `## Evidence`                        | Extra claim → evidence rows that a standard green suite doesn't cover.                                          |
| `## Project rules`                   | Checklist items, or `See <file> §<heading>` references to the rules where they already live — applied during Implement's self-review. |
| `## Reindex / regeneration triggers` | Changes that demand an out-of-band step someone must be told about.                                             |

Without a contract, the skills still function: they discover commands from the package manifest, `Makefile`, and CI
workflow, then **demand confirmation from you before treating any output as proof**. Once written, the contract spares
the next session that round-trip.

This is the exact reason the skillset is portable. A hardcoded `docker compose exec db psql -d myapp` is not slightly
wrong in a Go repo; it's an instruction that's actively corrupted. Commands live in the repo that owns them.

## Your Backlog and the Work Under Way

Everything subpowers keeps for you is in `.subpowers/`, in the main checkout of the repo. Git ignores the folder, and
sessions in linked worktrees use the same one.

| File | Holds |
|:-----|:------|
| `backlog.md` | The features you have in mind, one bullet each. The agent adds one only when you say so, and deletes it when the feature is finished. |
| `active.md` | The one plan under way: goal, `## Done when`, `## Tasks` and `## Notes`. It is deleted when the work is finished. |
| `plans/` | Plans that wait, each named under its bullet in the backlog. |
| `decisions/`, `design/` | Your lasting decisions and the page canvases. A project that has them in `docs/subpowers/` keeps them there. |
| `profile.md` | Your settings, below. |

There are no handoff notes, status reports, suggestion files, audits or plan archives. Small changes write nothing at all.

**Plans are not committed** unless you ask for it: put `` - `dir:` docs/plans `` under `## Plans` in the contract, and each
finished plan is saved in that folder with the work it describes.

**With autopilot:** a run can take its work from the backlog or from `active.md`. When an item ships, the run deletes its
bullet or ticks its task. See [autopilot](plugins/autopilot#your-backlog-and-the-plan-under-way).

`profile.md` is optional and holds up to three lines:

| Line | Values | Default |
|:-----|:-------|:--------|
| `reply:` | `adhd` adds [`hooks/reply-adhd.md`](subpowers/hooks/reply-adhd.md) (first line to act on, a state line, a last `Next:` line the user can act on at once); `plain` leaves it out | `plain` |
| `language:` | the language replies are written in | `English` |
| `questions:` | the most questions per message, 1–3 | `3` |

A repo without one reads `~/.config/subpowers/profile.md`, then the defaults. In a file with some lines missing, they are
added and announced once, with `reply: adhd`, the shape such files had before 4.0.

## Per-Project Overrides

A project-level `.claude/skills/subpowers-plan/` shadows nothing — plugin skills are namespaced — but two skills
answering to the same purpose is confusion, not flexibility. Prefer changing the contract. Fork a skill into a repo only
when that project's *process* genuinely differs, not just its commands.

## When a Turn Ends

No subpowers hook runs when a turn ends, so nothing blocks a finished reply or sends the agent back. Running the checks
before work is called done is the job of `subpowers-check`, and that depends on the agent following it. To have failing
checks stopped by a tool, run them in a git hook or in CI.

## The Lock Hook

Grilling only works if nothing is built before you answer. Before every `Edit`, `Write` or `NotebookEdit` call (and
Antigravity's `edit_file` and `write_file`), `hooks/lock.py` reads the current turn from the transcript and denies a
write inside the repo while no message kind has been stated yet, or while the stated kind is `new idea` or
`sidetrack`. Writes outside the repo (the session scratchpad, memory) and to `.subpowers/` pass. In a linked worktree it
points a write to `.subpowers/` at the main checkout. The lock goes by the kind the agent states and does not check it against your
message. A write through `Bash` (`sed -i`, a heredoc) is not locked.

## The Guard Hook

Prose rules can be skipped; a guard cannot. Before every `Bash`, `Read`, `Grep`, `Glob`, `Edit`, `Write` or
`NotebookEdit` call, `hooks/guard.py` matches the tool name (full match) and the call's input as JSON (search) against
the contract's `## Guards`, then the plugin's defaults in
[`hooks/guards.md`](subpowers/hooks/guards.md). The first match decides: `deny` blocks the call and hands the agent the
guard's reason, `ask` turns it into a permission prompt, `allow` lets it through, which is how a contract overrides a
default. For an edit, the input a pattern sees is `{"path": "<file>", "added": "<new text>"}`, never the text being
replaced, so removing a `TODO` passes and adding one does not. An `ask` asks once per session: when the user approves it and the call runs, a `PostToolUse` hook remembers
that guard for the session, and its later matches go through without a prompt. A new session asks again.

The defaults hold in every repo, contract or not: no force-push, no whole-repo destructive git, no install and no
read of a `.env` secrets file (`.env.example` excepted) without a prompt, and no shortcut marker (`TODO`, `FIXME`,
`noqa`, `type: ignore`, `@ts-ignore`, a skipped test) added to a non-Markdown file without one. Use contract guards for the project's own rules a single tool call breaks; rules
that need judgment belong under `## Project rules`. A `## Guards` bullet the hook cannot parse guards nothing, so the hook
names it in a message once per session, as it does a guard on a tool the hook never sees.

## Upgrading to 6.0

* The backlog, the plan under way and your settings are in `.subpowers/`, which git ignores. Your profile moves there by
  itself. `pilot:` and `plugin:` lines in it do nothing any more and can go.
* `docs/subpowers/plans/`, `suggestions/` and `audits/` are no longer written, and nothing deletes them. Put what you
  still want into `.subpowers/backlog.md`, rewrite an unfinished plan as `.subpowers/active.md`, then delete them.
  `decisions/` and `design/` go on working where they are.
* Finished plans are not committed. To have them committed, name the folder in the contract: `` - `dir:` docs/plans `` under
  `## Plans`. `dir: none` still works and means the same as leaving the section out.
* The guard on the plan archive and the contract's `doc-outline` and `doc-section` commands are gone.

## Upgrading to 5.0

* The gate and review hooks are gone: nothing runs or blocks when a turn ends. `## Gates` and `## Review` in a contract
  no longer do anything. Move a gate command that is missing from `## Commands` there, then delete both sections.
* The init skill is gone: `subpowers-check` finds the commands and offers the contract the first time one is needed.
* `.git/subpowers/` is no longer used and can be deleted.

## Upgrading to 4.1

* Grilling is one pass with no summary to confirm: your answers are Locked as given. Page decisions files gain
  `## Locked`, `## Deferred` and `## Discretion`; existing approved entries count as Locked, no rewrite needed.
* Board badges are gone: a board's place on the canvas is its state. Delete the `labels:` bullet from
  `docs/subpowers/design/index.md`.

## Upgrading to 4.0

* `hooks/reply.md` is gone: the rules for every message are `hooks/core.md`, and the ADHD reply shape is
  `hooks/reply-adhd.md`, used when `docs/subpowers/profile.md` says `reply: adhd`. Your existing profile gets
  `reply: adhd`, `language: English` and `questions: 3` on the first prompt; edit them there.
* Every reply states its message kind; a `new idea` or `sidetrack` turn cannot write to the repo.
* Guards now see edits. A contract guard on `Edit`/`Write` matches `{"path", "added"}`, not the raw tool input.
* A shortcut marker added to code asks first; a contract `allow` turns off one a repo uses on purpose.
* Skills cite the core rules instead of `subpowers-spec` Step 2.

## Upgrading to 3.5

* The reply shape moves into the plugin (`hooks/reply.md`), added to every prompt and judged by the review hook. Delete
  a copy of it from your own `CLAUDE.md` so the two never drift.

## Upgrading to 3.1

* The first prompt after upgrading asks you to confirm the pilot, then adds a `plugin:` line to
  `docs/subpowers/profile.md`. Delete a `docs/subpowers/settings.md` left by 3.1.0. Design canvases are always local
  files under `docs/subpowers/design/`; export any hosted canvas there.
* `## Design` leaves the contract: move its `covers:`, `primitives:`, `icons:`, `labels:` and `workflow:` bullets to
  `docs/subpowers/design/index.md` (template: `subpowers/templates/design.md`), and any board state or approved
  version to `docs/subpowers/decisions/`.

## Upgrading to 3.0

* Artifacts move under `docs/subpowers/`; `## Plans` `dir:`/`archive:` paths and `## Design` `preferences:`/`decisions:`
  are gone. Move existing plans to `docs/subpowers/plans/` and design decisions to `docs/subpowers/decisions/`.
* Delete `.claude/.gate-green`, `.claude/.gate-red` and their `.gitignore` lines; state now lives in `.git/subpowers/`.
* The review no longer splits shape from substance; `.git/review-shape.jsonl` can be deleted.
* The default guard against reading a whole plan is gone; reading outline-first stays a skill rule.

## Validating changes

```bash
uvx prek install          # once: run the hooks on every commit
uvx prek run --all-files  # on demand
```

`--all-files` checks only files git tracks: `git add` new files, or pass them with `--files`, before trusting a green run.

The hooks run file hygiene, `ruff` on the scripts, and `scripts/validate.py`, which also runs alone as
`python3 scripts/validate.py`. The hooks' tests run with `uvx --with pytest pytest tests` locally and in CI. The
validator checks the manifests parse and agree with `VERSION`, that every marketplace entry has a unique name and a
valid source, that no plugin in this repo has a separate setup command, that the hooks manifest parses and every script it
runs exists, that each skill's
frontmatter `name` matches its directory, that every `subpowers-<name>` mention resolves to a skill that exists, that
cross-skill `Step N` citations point at real sections, that every `## Section` a skill cites is defined in the contract
template or the plan layout, that every contract command a skill cites is a row in the template's `## Commands`, that every contract `key:` a
skill cites is a bullet key in the template, that the template documents `## Project rules` references and every skill applying that
section resolves them, that every template path a skill cites resolves inside the installed plugin, that
whole-repo destructive git commands appear only as prohibitions, that every default guard parses and its regexes
compile, and that no skill file carries trailing whitespace or
tabs.

CI runs the same hooks on every push and pull request via
[`.github/workflows/validate.yml`](.github/workflows/validate.yml).

## License

MIT — see [LICENSE](LICENSE).
