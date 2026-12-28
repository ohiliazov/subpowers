---
kind: audit
status: recorded
pilot: ohiliazov
updated: 2026-12-28
---

# Autopilot: independent review

A sub-agent that did not write the plugin reviewed it before its first release. It reproduced 20 findings in throwaway
repositories: 2 critical, 15 important, 3 minor. All were fixed, each with a test, and its scripts were run again on the
fixed code.

| # | Finding | Now |
|---|---|---|
| 1 | Approval could be skipped by calling the script through a variable or function | The hook records that the owner is being asked; `approve` starts only with that record, once. Indirect calls are denied |
| 2 | Commits off the item's branch were lost with the worktree | They move onto the branch, or get one beside it, and the note names it |
| 3 | A crash in `ship` made shipped work look failed | The commit is recorded before it lands, and `ship` picks up from there |
| 4 | A deleted worktree made a run impossible to end | Ending never fails on one item; what went wrong goes to the owner |
| 5 | A live run could be taken over after 45 quiet minutes | Every tool call of the run's session and agents counts as a sign of life, and a session that lost the run is held to nothing allowed |
| 6 | Agents lost their guard when the owner stopped the run | They stay bound after it ends |
| 7, 12, 17 | The shell reader missed pushes, and saw some that were text | A reader that follows quotes, comments, here-documents, redirections and nested shells |
| 8, 18 | Deploy tools were missing, and harmless reads were denied | `outward.py` holds both, with tests for each form |
| 9 | Commits the owner removed came back | The line starts again from what the owner kept, and the old one stays on `on-autopilot/removed/…` |
| 10 | Landing moved a branch the owner was rebasing | It waits for a rebase or bisect |
| 11 | The branch for a pull request was gone after `ship` | It stays until the run ends |
| 13 | Checks found the owner's installed packages | They run in a worktree outside the checkout |
| 14 | A goal reached during an interrupted `ship` was missed | The goal is judged with the checks, on the same commit |
| 15 | Writing notes kept a run going for ever | Only items that get further count, and an item has 8 failed checks |
| 16 | Waiting for a background command ended the run | It is waited for, unless it is a server |
| 19 | The owner's checkout and state were open to shell commands | Writes, `git add`, and removal of worktrees and state are denied there |
| 20 | Merges counted as work, ignored files vanished silently, the target branch was not shown, "stop the …" stopped a run, `/clear` locked a run | All five fixed |

**Not covered by the review or the tests:** a live session, Jira, GitHub, and Linux. CI covers Linux once this is pushed.
