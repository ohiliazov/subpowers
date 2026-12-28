---
name: subpowers-debug
description: >
  Use when a test fails, behaviour is wrong, or an error's cause is unknown.
  Finds the root cause before any fix. Not for: a known cause with a clear
  fix (`subpowers-implement`), how code works (`subpowers-explore`). Trigger
  on: "test fails", "broken", "error", "bug", "doesn't work", "why is".
---

# Debug

<directives>
Goal: the root cause, proven by a failing test and removed by one change. Not making the symptom disappear: a retry, a catch-all, a longer timeout or a special case that turns the test green without explaining the failure is a workaround. Not "correct" as you imagine it: a written decision or design defines correct.
</directives>

## Steps

1. **Read the whole error**: stack trace, lines, message.
2. **Reproduce it reliably.** When you cannot, that is the first finding: report what you tried.
3. **Look at recent change**: `git log --oneline -10`, then the diffs of files on the failing path only.
4. **Find the failing layer.** Log at each boundary (API, service, datastore) and run once. Check state directly with
   the contract's `## Inspect`; use a browser only for visual failures.
5. **State one hypothesis**: "The root cause is X because Y", where Y is something you observed.
6. **Write the failing test** in the project's idiom and run it with the contract's `test-one` (without a contract, `subpowers-check` finds it first). It fails for the
   hypothesised reason, not a missing import or a broken fixture.
7. **Fix.** Remove the diagnostic logging, change one thing at the root cause, pass the test, then run the full suite
   through `subpowers-check` with its bounded output.
8. **Stop at three strikes.** A failed fix returns to step 1 with what it taught; count the attempts in the plan's
   `## Corrections` or the session scratchpad. After 3 failed attempts, or three reports that it is still broken,
   stop patching: name the assumption the attempts shared and ask one question that
   would settle it.
9. **Undo only your own work.** Whole-repo resets and restores are forbidden: the tree may hold work that is not yours.
   Name the files you changed and offer `git restore -- <paths>` or
   `git stash push -m "debug: <hypothesis>" -- <paths>`, then wait for the answer.

## Done when

- The root cause is stated with the observation that confirmed it.
- The reproducing test failed before the fix and passes after it; the full suite is green through `subpowers-check`.
- In a plan: the fix is recorded in `## Corrections`; after three strikes, the plan is set to `status: blocked` with a
  one-sentence `blocker` and reported.
- Handed back to the plan task or implement step the failure interrupted.
