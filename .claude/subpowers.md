# Subpowers contract

## Commands

| Key | Command | Notes |
|-----|---------|-------|
| `test` | `uvx --from pytest pytest tests -q` | Hook behaviour, the bar for "tests pass" |
| `test-one` | `uvx --from pytest pytest <tests/test_file.py::test_name> -q` | Used in the TDD red step |
| `lint` | `uvx prek run --all-files` | ruff check and format, JSON/YAML, `scripts/validate.py` |

## Gates

- `uvx prek run --all-files`
- `uvx --from pytest pytest tests -q`

## Review

- `model: sonnet`

## Evidence

| Claim | Required |
|-------|----------|
| A hook works in a live session | A `claude -p --plugin-dir subpowers` run in a scratch repo shows the hook firing |
| A skill or core rule changes behaviour | `subpowers-retrospective-eval` on sessions run after the change |

## Project rules

- See `../CLAUDE.md` §Code style
- See `../CLAUDE.md` §Scope philosophy
- [ ] A hook change lands in both `subpowers/hooks/hooks.json` and the Antigravity `subpowers/hooks.json`.
- [ ] `VERSION`, `subpowers/.claude-plugin/plugin.json` and `subpowers/plugin.json` carry the same version.
