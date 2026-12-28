# Subpowers

A workflow for coding agents that refuses to skip steps: **explore → spec → design → plan →
implement → debug → check**. One rule per skill, and a hard line between "I think this works"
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

| Plugin | What it does | Set up a project with |
|:-------|:-------------|:----------------------|
| [`subpowers`](subpowers) | The workflow this README describes. | `/subpowers:subpowers-init` |
| [`not-again`](plugins/not-again) | Finds what your agent keeps getting wrong, from its own past sessions. | `/not-again:not-again-init` |
| [`autopilot`](plugins/autopilot) | Works on a goal without you, item by item, until a stop condition you approved is met. | `/autopilot:autopilot-init` |

```bash
claude plugin install not-again@subpowers
claude plugin install autopilot@subpowers
```

Every plugin here has an init skill named `<plugin>-init`. Run it once per project; running it again is safe, and
`scripts/validate.py` refuses a plugin without one.

To add a plugin, put it in `plugins/<name>/` and append an entry to
[`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json). Its `source` is that folder, or a GitHub repo
(`{"source": "github", "repo": "owner/name"}`) for code that has to stay private.

## The Skills

| Skill                 | The Rule                                                   | Invoke when...                                                           |
|:----------------------|:-----------------------------------------------------------|:-------------------------------------------------------------------------|
| `subpowers-init`      | Only commands that really ran go in the contract.          | You start using subpowers in a repo, or its setup broke.                 |
| `subpowers-explore`   | Read-only. No writes, no code changes.                     | You need to know "how X works" without triggering code changes or plans. |
| `subpowers-spec`      | Decisions first; grill new ideas; lock the *what*.         | A message brings a new idea, or "done" is still fuzzy.                   |
| `subpowers-design`    | Page first; approvals Locked; finish with approved only.   | A page or component needs drawing, or a canvas has comments to answer.    |
| `subpowers-plan`      | Scope and sequence multi-file work in writing before code. | The change spans several files or systems.                               |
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
  Deferred. A `sidetrack` is named in one line with one question: finish first and park it as a suggestion, or switch
  now.
* **Judgement:** the agent works out who uses the result and what they are trying to do, tests the premise against the
  strongest alternative, and says when it disagrees. Facts it looks up; decisions it asks; delegated choices it makes.
* **Written decisions first:** rules files, the contract, `docs/subpowers/decisions/`, the design index and the plan
  outrank your latest message. A conflicting message is quoted against the decision and grilled; urgency never
  suspends one. A Locked decision changes only by your word: no edit, tool or complaint reopens it.
* **Production grade only, weaker options refused once:** shortcuts (stubs, fakes outside tests, hardcoded stand-ins,
  deferred TODOs, skipped checks, workarounds) are never offered. When your own message asks for something weaker, the
  agent says once what is better and what it costs, builds it only when you repeat the request in your own words, and
  records that as a dated decision.

They cross-reference each other deliberately to prevent AI scope-creep. The plan state-block schema lives only in
`subpowers-plan`; the evidence bar lives only in `subpowers-check`; a project's own conventions live only in that
project's contract (below).

There is deliberately no separate review skill. Independence in review comes from **context isolation**, not from which
file the instructions live in — an author reviewing their own work agrees with themselves whether the checklist sits in
a skill of its own or inline. So mechanical checks run inline (`implement` §3), and anything turning on judgment is
dispatched to a sub-agent that receives the diff and the project rules and none of the author's reasoning.

## The Project Contract

The skills dictate the process. Your repo dictates the commands. The seam between them is one file: **
`.claude/subpowers.md`** in the project root.

`/subpowers:subpowers-init` finds your commands, runs them and writes the contract once you approve it. To write it by hand,
copy [the template](subpowers/templates/subpowers.md), fill in what applies and delete the rest:

| Section                              | How the skills use it                                                                                          |
|:-------------------------------------|:----------------------------------------------------------------------------------------------------------------|
| `## Commands`                        | `test`, `test-one`, `typecheck`, `lint`, `build` — run verbatim by Check, Implement, and Debug. Optional `doc-outline` and `doc-section` let Plan read a plan's headings and one section at a time. |
| `## Gates`                           | Commands the Stop hook runs before a turn may end, whenever the tree changed since the last green run.          |
| `## Guards`                          | Tool calls the PreToolUse hook denies, puts to the user or allows, ahead of the plugin's default guards.         |
| `## Inspect`                         | Direct read-only state checks, strictly preferred over guessing or clicking through a UI.                       |
| `## Plans`                           | `dir: none` keeps plan files off disk. Otherwise plans live in `docs/subpowers/plans/`, are found by a grep over their state blocks, read outline-first, and the archive stays closed unless asked. |
| `## Evidence`                        | Extra claim → evidence rows that a standard green suite doesn't cover.                                          |
| `## Project rules`                   | Checklist items, or `See <file> §<heading>` references to the rules where they already live — applied during Implement's self-review. |
| `## Reindex / regeneration triggers` | Changes that demand an out-of-band step someone must be told about.                                             |

Without a contract, the skills still function: they discover commands from the package manifest, `Makefile`, and CI
workflow, then **demand confirmation from you before treating any output as proof**. They will offer to write the
contract so the next session skips that round-trip.

This is the exact reason the skillset is portable. A hardcoded `docker compose exec db psql -d myapp` is not slightly
wrong in a Go repo; it's an instruction that's actively corrupted. Commands live in the repo that owns them.

## Artifacts

Everything the skills write lives under `docs/subpowers/`, defined once in `subpowers-plan` §2:

| Folder         | Holds                                                                  |
|:---------------|:-----------------------------------------------------------------------|
| `plans/`       | Specs and plans; finished ones move to `plans/archive/`.               |
| `suggestions/` | One improvement per file: `open`, `accepted` or `rejected`.            |
| `decisions/`   | Design taste and each page's Locked, Deferred and Discretion lists.    |
| `design/`      | `index.md` (what the designs cover, primitives, icons) and every page canvas. |
| `audits/`      | Review reports from implement's escalation and plan's phase close.     |

Every artifact opens with `kind`, `status`, `pilot` and `updated`. Suggestions come from review: duplication outside a
diff, findings outside the task, phase-close findings, parked sidetracks. Nothing in one is acted on without your yes; an
accepted one goes to implement when it is 1-2 files with a settled purpose and through spec otherwise, and the
resulting work records it in `from`; a rejected one keeps its reason so it is not raised again.

`pilot` names who drove the agent. It comes from `docs/subpowers/profile.md`, which is git-ignored: the profile hook
(`UserPromptSubmit`) asks the agent to collect a name, handle or email on the first prompt in a repo without one. The
same file holds a `plugin:` line with the version the pilot was confirmed with; when a newer plugin runs, the hook
asks again and one `keep` confirms it. The same file holds three settings the hook renders into the core:

| Line | Values | Default |
|:-----|:-------|:--------|
| `reply:` | `adhd` adds [`hooks/reply-adhd.md`](subpowers/hooks/reply-adhd.md) (first line to act on, a state line, a last `Next:` line the user can act on at once); `plain` leaves it out | `plain` for a new pilot; a profile written before 4.0 gets `adhd`, the shape it had |
| `language:` | the language replies are written in | `English` |
| `questions:` | the most questions per message, 1–3 | `3` |

Missing lines are added with their defaults and announced once. A repo without a profile reads
`~/.config/subpowers/profile.md`, then the defaults. Designs are always local, one HTML file per page
under `docs/subpowers/design/`, never a published Artifact. Subpowers data lives under `docs/subpowers/`;
`.claude/subpowers.md` only says how the repo runs.

## Per-Project Overrides

A project-level `.claude/skills/subpowers-plan/` shadows nothing — plugin skills are namespaced — but two skills
answering to the same purpose is confusion, not flexibility. Prefer changing the contract. Fork a skill into a repo only
when that project's *process* genuinely differs, not just its commands.

## The Gate Hook

The skills can only ask for evidence; the plugin's Stop hook enforces it. When a turn ends, `hooks/gate.py` reads the
contract's `## Gates`, fingerprints the working tree's content (tracked and untracked non-ignored files, independent of commits), and runs the
gates only if that fingerprint differs from the last green one. A failure blocks the turn and hands the agent the
command and its last 40 lines. Each failing tree is reported once: stopping again on it, including on a turn that
changed nothing, is allowed with a warning rather than looping. The repo is `CLAUDE_PROJECT_DIR`, so a `cd` elsewhere
does not move the gate. State lives in `.git/subpowers/`. The hook times out after 600 s. No contract, or no `## Gates`, and the hook does nothing.
While the gates run, `.git/subpowers/gate-running` holds the hook's pid, so a gate command that runs the hook again
(a test suite that exercises it, say) finds it running and passes instead of recursing.

The gates are shell commands from the repo's own contract and run at every changed Stop with no prompt, like any
project hook: enable the plugin only in repos whose contract you trust.

## The Review Hook

Gates check what tools can check; `hooks/review.py` checks the rest. When a turn ends in a repo whose contract has a
`## Review` section and the turn or the working tree changed since the last review, the hook sends the turn (assistant
messages and tool inputs since the last user message, capped at 40,000 characters), with your message and the
previous reply as context, to a separate `claude -p` judge with no tools, no hooks and no saved session. Without your
message the judge could not tell whether an idea was challenged or a sidetrack named. The rules it judges against are
the core rendered from your profile, the `SKILL.md` of every subpowers skill loaded in the turn, the section's
backticked paths, every `CLAUDE.md` from the repo's parent up to `~` and `~/.claude/CLAUDE.md`. A
`model: <name>` bullet picks the judge's model (default `sonnet`). A violation blocks the turn
with each rule, where it broke and why, and asks for the correction only, since the answer is already on screen; the
next stop is allowed, so a disputed verdict never loops. A turn that only talks is reviewed too; the same turn on the
same tree is reviewed once. A judge that
fails or times out (240 s) lets the turn end with a `review not run` warning. No contract, or no `## Review`, and the
hook does nothing. Each review is one model call and counts against your usage.

Before any judge, in every repo, the hook checks the questions for free: a reply with more `❓` questions than
the profile's `questions:` allows, or a `❓` without its `➡️` recommendation line, is blocked with what is wrong.

## The Lock Hook

Grilling only works if nothing is built before you answer. Before every `Edit`, `Write` or `NotebookEdit` call (and
Antigravity's `edit_file` and `write_file`), `hooks/lock.py` reads the current turn from the transcript and denies a
write inside the repo while no message kind has been stated yet, or while the stated kind is `new idea` or
`sidetrack`. Writes outside the repo (the session scratchpad, memory), to `docs/subpowers/profile.md`, and the
`.gitignore` line for it pass. Misnaming the kind to get past the lock is something the review judge checks. A write
through `Bash` (`sed -i`, a heredoc) is not locked; the judge catches it after the fact.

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
`noqa`, `type: ignore`, `@ts-ignore`, a skipped test) added to a non-Markdown file without one. Unless `## Plans` says `dir: none`, they also
keep `docs/subpowers/plans/archive` closed to reading unless the user approves (moving a finished plan into it, or
excluding it from a search, needs no prompt). Use contract guards for the project's own rules a single tool call breaks; rules
that need judgment belong to the review hook. A `## Guards` bullet the hook cannot parse guards nothing, so the hook
names it in a message once per session, as it does a guard on a tool the hook never sees.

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
`python3 scripts/validate.py`. The gate hook's tests run with `uvx --with pytest pytest tests` locally and in CI. The
validator checks the manifests parse and agree with `VERSION`, that every marketplace entry has a unique name and a
valid source, that every plugin in this repo has an init skill, that the hooks manifest parses and every script it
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
