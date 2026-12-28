# Agensi listing text

Paste each part into the matching field at agensi.io/dashboard/submit.

## Name (60 max)

Not Again — Agent Improvement Through Session Analysis

## Summary (300 max)

Find repeated mistakes, ignored instructions and recurring agent errors in Claude Code and Codex sessions. Get a one-page report with examples, likely causes and up to 3 ranked fixes. You choose which changes to apply, then compare later sessions to see what improved.

## What it does

- Analyzes local Claude Code and Codex session history for one project
- Sorts what happened into four groups: asked and done, asked but not done, done without being asked, and left alone
- Finds the patterns that repeat, what sets them off, and how often they happen
- Explains the likely cause, what else was considered, and how sure it is
- Suggests up to 3 exact changes, ranked, and applies only the ones you accept
- Compares sessions before and after a change, and says "inconclusive" when the evidence is thin

## Who it's for

| Who | What they get | A request to try |
|---|---|---|
| Developers who keep correcting their agent | What sets the mistakes off, and what to change first | Why do I keep having to correct my agent? |
| Anyone whose CLAUDE.md gets ignored | Whether the rule is missing, vague, contradicted or just not enforced | Why does it keep ignoring my rules? |
| Anyone who just changed their setup | A before and after comparison | Did my last CLAUDE.md change help? |
| Teams using both Claude Code and Codex | The same checks counted for each agent | Give both my agents a checkup on this project |

## Description

**You corrected it yesterday. Today it did it again.**

Did your agent skip tests again, even though CLAUDE.md or AGENTS.md says to run them? Not Again compares sessions where it followed the rule with sessions where it missed it. You can see what changed and decide whether to clarify the rule, add a check or leave it alone.

### A self-improvement loop for your coding agent

Run the same session analysis after a fix. The report shows whether the mistake happened less often or whether you need more examples to tell.

### How it works

1. **Starts from your concern.** Ask about one problem, or ask for an open checkup.
2. **Compares what you asked with what was done.** What it delivered, what it dropped, what it added (helpful or unwanted), and what it left alone, including things it should have told you.
3. **Finds patterns and counts them.** A pattern must appear in at least 2 sessions. Times it went right are counted too, so a habit and a rare slip look different.
4. **Explains the cause.** It checks your instructions, your setup and how the request was put, says what it ruled out, and how sure it is.
5. **Suggests, then asks.** At most 3 ranked changes with the exact text. You choose.

The report always has the same sections, so you can compare one checkup with the next.

### Frameworks & tools

Reads Claude Code and Codex session files. Three Python scripts using only the standard library, with no network calls and no accounts or keys. Comparisons use Fisher's exact test with Holm's correction for several checks.

### Why this beats prompting it yourself

Ask an agent "why do you keep doing this?" and it makes up an answer about itself. This skill makes it look at the record, point to the session, turn and line for each claim, count what went right as well as wrong, and test a second explanation before settling on one.

### Use cases

- Find out why a rule keeps being skipped before you rewrite it again
- See which extras your agent adds that you keep undoing
- Check whether a new rule, skill or hook changed anything

### Known limitations

- An AI model does the reading and judging. Every claim points to a line, so look up any that matter.
- A before and after verdict needs at least 10 counted moments from 3 sessions on each side. New projects mostly get a first picture.
- It shows that behaviour changed, not what caused it. A new model or different work can also explain a change.
- It hides common key and password formats when reading sessions, not every possible secret.
- Session text is read by the AI agent you already use, under that agent's own privacy terms.

## Technical details

- Needs Python 3.9 or newer and an agent that can run commands on the computer where the sessions are stored. Web and phone chats cannot see them.
- Reads `~/.claude/projects` and `~/.codex/sessions` (and `CLAUDE_CONFIG_DIR` or `CODEX_HOME` if set). Subagent sessions are left out.
- Writes `report.md`, `observations.md`, `checks.md` and `scores.csv` to `not-again/` in your project. The folder ignores itself in git, so reports stay private.
- Cursor, Gemini CLI and other agents' histories are not supported.

## Compatibility note

Requires Python 3.9+ and local Claude Code or Codex session history. Not for web or phone chats.

## See it in action

Use the text of `skills/not-again/references/example-report.md`. Keep its first line, which says the project is invented.

Request: "It keeps telling me things work when they don't. Why?"

## Permissions to confirm

- Runs commands: yes (Python, git log, git show)
- Reads files: yes (project rules, local session history)
- Writes files: yes (its output folder; other files only after a yes)
- Network: none

## Categories

1. Agents & Orchestration
2. Prompt & Skill Engineering
3. Testing & Debugging

## Tags

agent-improvement, self-improvement, session-analysis, repeated-mistakes, claude-code, codex, retrospective

## Price

Free.

## FAQ

**Does it send my sessions anywhere?**
The scripts make no network calls. The agent you already use reads the parts it scores, as it reads any file you give it.

**Will it rewrite my CLAUDE.md?**
Only if you accept a proposed change.

**I only have a few sessions. Is it useful?**
You get a first picture with examples. It will not claim a trend from a handful of moments.

**Does it work with Cursor?**
Not yet. It reads Claude Code and Codex history only.
