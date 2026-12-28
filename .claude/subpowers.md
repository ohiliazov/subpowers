# Subpowers contract

## Commands

| Key | Command | Notes |
|-----|---------|-------|
| `test` | `uvx --from pytest pytest tests -q` | Hook behaviour, the bar for "tests pass" |
| `test-not-again` | `(cd plugins/not-again && uvx --from pytest pytest tests -q && python3 build.py)` | Not Again's scripts, and its Agensi limits |
| `test-autopilot` | `uvx --from pytest --with pytest-xdist pytest plugins/autopilot/tests -q -n auto` | Autopilot's scripts and hooks |
| `test-one` | `uvx --from pytest pytest <tests/test_file.py::test_name> -q` | Used in the TDD red step |
| `lint` | `uvx prek run --all-files` | ruff check and format, JSON/YAML, `scripts/validate.py` |

## Evidence

| Claim | Required |
|-------|----------|
| A hook works in a live session | A `claude -p --plugin-dir <plugin folder>` run in a scratch repo shows the hook firing |
| A skill or core rule changes behaviour | `subpowers-retrospective-eval` on sessions run after the change |

## Project rules

- See `../CLAUDE.md` §Code style
- See `../CLAUDE.md` §Scope philosophy
- [ ] No subpowers hook runs when a turn ends. Autopilot's Stop hook acts only in a session that holds a run.
- [ ] A hook change lands in both `subpowers/hooks/hooks.json` and the Antigravity `subpowers/hooks.json`.
- [ ] `VERSION`, `subpowers/.claude-plugin/plugin.json` and `subpowers/plugin.json` carry the same version.
- [ ] No plugin has a separate setup command. Its skills set a project up on first use, and doing so again loses nothing.
- [ ] A plugin that writes files into a project keeps private output out of git by itself.
- [ ] Not Again's version is the same in both its `plugin.json` files and `skills/not-again/SKILL.md`.
