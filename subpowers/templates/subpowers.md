# Subpowers contract

Copy this file to `.claude/subpowers.md` in a project root and fill it in.
The subpowers-* skills read it instead of hardcoding any stack. Every command
below is run verbatim, so paste commands you have actually run in this repo.
Delete any section that doesn't apply — an absent section is handled; a wrong
command is not.

## Commands

Run from the repo root unless the command itself cds.

If this repo has a canonical dev-ops entry point — a `Makefile`, a `justfile`, a
`scripts/` wrapper — point every row at that instead of at raw `docker`/`curl`/
`psql` invocations, and add a missing subcommand there rather than pasting a raw
command here. A wrapper follows the repo when ports, container names, or auth
change; a raw command pasted into this file silently goes stale.

| Key | Command | Notes |
|-----|---------|-------|
| `test` | `<full test suite>` | The bar for "tests pass" |
| `test-one` | `<single test, with a placeholder>` | Used in the TDD red step |
| `typecheck` | `<static type check>` | Omit the row if the stack has none |
| `lint` | `<linter/formatter check>` | |
| `build` | `<production build>` | |
| `run` | `<start the app locally>` | |
| `doc-outline` | `<print a doc's headings with line numbers, <file> placeholder>` | Read before any plan or long doc; omit to fall back to `grep -n '^#'` |
| `doc-section` | `<print one section of a doc, <file> "<heading>" placeholders>` | Reads one plan section instead of the whole file |

Add a row for any check that is **load-bearing but not implied** by the others —
a build step that catches what the typechecker can't, a migration check, a
codegen freshness check. If a claim can only be verified by that command, it
belongs here, with a note saying which claim it backs.

## Gates

Commands the plugin's Stop hook runs before a turn may end, one backticked
command per bullet, run from the repo root in order. They run only when the
working tree's content differs from the last green run, so keep them to checks
that are fast enough to run on every changed turn. A failing gate blocks the
turn with the command's last 40 lines, once per tree state: stopping again on
the same failing tree is allowed with a warning. The hook times out after 600 s
and keeps its state in `.git/subpowers/`. Replace the placeholder below; an
unfilled `<...>` bullet is skipped.

- `<lint command>`

## Review

Rule files the plugin's review hook judges a finished turn against, one
backticked path per bullet, relative to the repo root. Every `CLAUDE.md` above
the repo up to `~`, and `~/.claude/CLAUDE.md`, are added automatically. An
optional `model: <name>` bullet picks the judge (default `sonnet`). The judge
runs only when the working tree changed since its last review, and a violation
blocks the turn once with the rule and the reason. Delete this section to turn
the review off; an unfilled `<...>` bullet is skipped.

- `CLAUDE.md`

## Guards

Tool calls the plugin's PreToolUse hook stops before they run: the unskippable
form of a rule a tool call can break. One bullet per guard,
`- <deny|ask|allow> `<tool regex>` `<input regex>` — <reason>`. The tool regex
must match the whole tool name; the input regex is searched in the call's input
as JSON (`{"command": "git push"}`). The first matching guard wins: `deny`
blocks the call and hands the agent the reason, `ask` puts it to the user,
`allow` lets it through. Put narrower guards above broader ones.

The hook sees only `Bash`, `Read`, `Grep` and `Glob` calls; a guard on another
tool guards nothing and is named in a warning. These run before the plugin's
default guards (`hooks/guards.md`: force-push, whole-repo destructive git,
installs, reading `.env` secrets, the plan archive), so an `allow` here
overrides a default. An unfilled `<...>`
bullet is skipped. Every other bullet here must be a guard: one the hook cannot
read guards nothing, and the hook names it once per session. A rule that needs
judgment goes in a file listed under `## Review` instead.

- ask `<tool>` `<input regex>` — <reason>

## Inspect

Direct, read-only ways to confirm real state in this project — preferred over
clicking through a UI or guessing. Fill in the ones that exist here.

```bash
# HTTP API — confirm a request/response shape or a computed value
# Datastore — confirm rows/columns/keys (read-only; schema changes go through migrations)
# Cache — confirm a key or its TTL
# Search index / queue / other backing service
# Logs
```

## Plans

Every subpowers artifact lives under `docs/subpowers/` (plans, suggestions,
decisions, audits; see `subpowers-plan` §2). To keep plan files off disk, make
`dir: none` the one bullet here; plans then stay in the conversation and the
handoff record is off. Without that bullet plans are written as usual.

## Design

- `workflow:` `<a file holding this project's own design process, followed in place of the canvas rounds>`
- `source:` `<link or path: a Figma file, a design canvas, mockups under docs/design/>`
- `covers:` `<which pages, screens or components it defines, and at which widths>`
- `primitives:` `<the one table (a Markdown or CSV file) listing every approved primitive by its code file>`
- `icons:` `<the one board holding every approved icon>`
- `labels:` `<badge text for created, selected and approved boards>`

Designs listed here are binding specs, not inspiration. The skills read the
relevant part before touching anything it covers, build it as drawn (structure,
styles, copy, order), and ask before any deviation. Design taste and each page's
decisions live in `docs/subpowers/decisions/`. `subpowers-design` reads the
rest when it draws: one canvas per page, the primitives table and the icons board
looked at first, and every board badged with its state. A `workflow:` file
replaces those canvas rounds with the project's own process; delete the bullet
to keep them. Delete this section if the project has no designs.

## Evidence

Extra claim → evidence rows specific to this project, appended to
`subpowers-check`'s table. One row per claim that a passing test suite does
*not* actually establish here.

| Claim | Required |
|-------|----------|
| | |

## Project rules

The condensed, checkable form of this project's own conventions — whatever
`CLAUDE.md`/`AGENTS.md`/the style guide says that a reviewer would flag. Group
by area. `subpowers-implement`'s self-review applies this section verbatim.

When the rule already lives in a file the agent reads anyway, point at it
instead of copying it: a line `See <file> §<heading>` stands for that whole
section, read in full wherever this section is applied. A copy drifts from its
source; a reference cannot. Keep checklist items here only for rules that have
no other home.

- See `CLAUDE.md` §Rules

### Consistency

- [ ] Checked sibling components/modules for the same category of issue — not
      just the specific spot pointed at — before calling it done? A pattern
      that holds in one place holds everywhere it logically applies.

### <Area, e.g. Frontend>

- [ ] ...

### <Area, e.g. Backend>

- [ ] ...

## Reindex / regeneration triggers

Changes that require an out-of-band step someone must be told about — a search
reindex, a cache flush, a client regeneration, a data backfill. Name the
trigger and the step.

- Changed `<function/schema/mapping>` → `<step to announce>`
