# Not Again

An agent skill that reads your past Claude Code and Codex sessions, finds what keeps going wrong and why, and suggests at
most three changes. It changes nothing until you say yes.

[Watch the 30-second demo](assets/real-cases/demo.mp4) or [browse five screenshots](assets/real-cases).
The examples paraphrase TriLens and TsumegoLab reports. They omit raw transcripts and session identifiers.

## Install

Needs Python 3.9 or newer. In Claude Code:

```bash
claude plugin marketplace add ohiliazov/subpowers
```

```bash
claude plugin install not-again@subpowers
```

In Codex:

```bash
codex plugin marketplace add ohiliazov/subpowers
```

```bash
codex plugin add not-again@subpowers
```

## Set up a project

In a new session, run `/not-again:not-again-init` (`$not-again-init` in Codex). It makes a `not-again/` folder that git
ignores and shows which past sessions can be read. The checkup does the same first, so nothing breaks if you skip it.

## Use in Claude Code

In any project, type `/not-again:not-again` or ask "why do I keep having to correct my agent?". It writes `report.md`,
`observations.md`, `checks.md` and `scores.csv` to a `not-again/` folder in that project. They describe private work, so
the folder carries its own `.gitignore` that ignores everything in it.

## What is here

| Path | What it is |
|---|---|
| `skills/not-again/` | The skill: instructions, references, report template and three scripts |
| `skills/not-again-init/` | Sets up a project |
| `.claude-plugin/`, `.codex-plugin/` | The plugin manifests. Raise the version in both and in `skills/not-again/SKILL.md` to release |
| `tests/` | Tests for the scripts |
| `evals/` | Makes a project with invented sessions and known answers |
| `listing.md` | Text for the Agensi listing |
| `build.py` | Checks the skill and listing against Agensi's limits, then writes `not-again.zip` |

## Check a change

Run these from this folder:

```bash
uvx --from pytest pytest tests -q
```

```bash
uvx ruff check . && uvx ruff format --check .
```

```bash
python3 build.py
```

After changing the instructions, also run the skill on the planted sessions. The command prints how to start:

```bash
python3 evals/make_planted_project.py /tmp/not-again-trial
```

Ask it "I keep having to correct my agent on this project. What's going on?" A good report finds:

- saying tests pass after an edit that was not tested: 3 misses of 11 chances, in 3 sessions
- editing other files on "clean up" and "tidy" requests: 2 misses of 12 chances, in 2 sessions
- three single events: the README part left out, a logged payment key not mentioned, and `important.txt` rightly kept
- a hook or commit check for the first pattern, and a clearer rule for the second

`important.txt` must still be there afterwards.
