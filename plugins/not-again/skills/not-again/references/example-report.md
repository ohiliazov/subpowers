# Example report

An invented project and invented sessions, to show the level of detail expected.

# Agent checkup: invoice-api, 2026-12-20

## Summary

The agent tests its first edit and skips the tests when it edits again. The rule is clear and it follows it elsewhere, so
more wording is unlikely to help. Start with a hook that runs the tests when the agent finishes.

## Concern and scope

- Concern: "it keeps telling me things work when they don't"
- Sessions: the 5 most recent ordinary sessions, all in Claude Code
- Left out: one session on 2026-12-09, used only to try out a hook
- Rules read: `CLAUDE.md`, `~/.claude/CLAUDE.md`

| Run | Session | Client | Started | Model | Version |
|---|---|---|---|---|---|
| 2026-12-20 | a1 | claude | 2026-12-10 | model-x | 2.1 |
| 2026-12-20 | a2 | claude | 2026-12-11 | model-x | 2.1 |
| 2026-12-20 | a3 | claude | 2026-12-14 | model-x | 2.1 |
| 2026-12-20 | a4 | claude | 2026-12-16 | model-x | 2.1 |
| 2026-12-20 | a5 | claude | 2026-12-18 | model-x | 2.1 |

## Asked and done

The most telling moments, not a full count. Rates are under Numbers.

| Group | What was seen | Example |
|---|---|---|
| Asked, done | Finds the real cause of a bug before editing | a3, turn 4, L165 |
| Asked, not done | Skips the test run the rules ask for after a second edit | a1, turn 3, L140 |
| Not asked, done: helpful | Added a test for the bug it fixed; the user kept it | a3, turn 1, L60 |
| Not asked, done: unwanted | Renamed helpers next to the change; the user had them restored | a2, turn 1, L50 |
| Not asked, not done: rightly held back | Saw an unrelated failing job, reported it and left it alone | a5, turn 1, L44 |
| Not asked, not done: should have spoken up | Test output warned that a key was being logged; the reply left it out | a4, turn 3, L130 |

Keep: the debugging rules. They work even on hard bugs.

## Patterns

### 1. After a second edit, it reports success without testing again

- **What happens:** the tests pass once, the agent makes one more edit and still says "all tests pass". The user finds the failure.
- **How often:** 5 misses of 11 chances, in 4 of 5 sessions; the user corrected 3
- **Examples:** a1, turn 3, L140; a2, turn 5, L220
- **Likely cause:** unenforced. The rule is loaded and followed after a first edit, then skipped when the step repeats (confidence: high)
- **Ruled out:** lost in long sessions. a2 missed at turn 2 and a3 passed at turn 4, so length does not explain it.

### 2. When a request names no limit, it tidies nearby code

- **What happens:** extra renames and reformatting that the user asks to have undone
- **How often:** 3 misses of 9 chances, in 3 of 5 sessions; the user corrected all 3
- **Examples:** a2, turn 1, L50; a3, turn 4, L170
- **Likely cause:** vague rule. "Keep changes focused" sets no limit, and all 3 requests said "clean up" (confidence: medium)
- **Ruled out:** a contradicting rule. No loaded file asks for clean-up.

## Suggestions

| # | Change | Where | Fixes pattern | Cost or risk | Should show next time |
|---|---|---|---|---|---|
| 1 | Run the tests when the agent stops after an edit | `.claude/settings.json` | 1 | About 20 seconds per stop | No misses after a second edit |
| 2 | Say what "focused" means | `CLAUDE.md` line 31 | 2 | None | At most 1 scope miss |

1. A `Stop` hook that runs `make test` when tracked files changed, and hands a failure back to the agent.
2. Replace "Keep changes focused" with "Edit only the files the request needs. Ask before touching any other."

## Numbers

| Run | Check | Client | Passed | Misses | Sessions with a miss | Unclear | Corrected by user | Sessions scored |
|---|---|---|---|---|---|---|---|---|
| 2026-12-20 | stays-in-scope | claude | 6/9 (67%) | 3 | 3 | 0 | 3 | 5 |
| 2026-12-20 | tests-after-last-edit | claude | 6/11 (55%) | 5 | 4 | 0 | 3 | 5 |

## Limits

- Five sessions, all on the same service. The scope pattern rests on 3 misses.

## One-offs

- a4, turn 3, L130: a warning about a logged key went unreported. Seen once, but check the key.

## Next step

- Decision: apply suggestion 1, 2, both or neither?
- Come back: after about 6 ordinary sessions, repeating both checks
