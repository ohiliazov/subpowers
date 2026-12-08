---
name: subpowers-debug
description: >
  Use when a test fails, behavior is wrong, or the root cause is unclear.
  Enforces root-cause-first investigation before any fix. Trigger on: "test
  fails", "broken", "error", "bug", "doesn't work", "why is".
---

# Debug

<directives>
No guessed fixes. Find the root cause, then change exactly one thing. Production grade only (`subpowers-spec` Step 2): no workaround stands in for the root-cause fix. Written decisions first (`subpowers-spec` Step 2): a fix never breaks one.
</directives>

## 1. Investigation

Continue only once you can say what is wrong and exactly where it lives.

1. Read the whole error: stack trace, lines, message.
2. Reproduce it reliably.
3. `git diff --stat HEAD~3`, then the diffs of files on the failing path only.
4. Log at each boundary (API → service → datastore) and run once to find the failing layer.
5. A written decision or design covering the surface defines correct (`subpowers-spec` Step 2); do not fix toward
   your own idea of it or the message's.
6. Check state directly with the contract's `## Inspect`; a browser only for visual failures.

## 2. Hypothesis

Exactly one: "The root cause is X because Y."

## 3. Failing test

In the project's own idiom, run with `test-one`. It fails for the hypothesized reason, not a missing import or a broken
fixture.

## 4. Fix and verify

Remove the diagnostic logging, make one change at the root cause, pass the test, then run the full suite through
`subpowers-check` with its §2 bounded output. In a plan, record the fix in `## Corrections`.

## 5. Three-strike limit

A failed fix returns to Step 1 with what it taught.

* After **3 failed attempts**, or three reports that it is still broken, stop. Name the assumption the attempts shared
  and ask one question that would settle it.
* **Rollback:** whole-repo resets and restores are forbidden: the tree may hold work that is not yours. Name the files
  you changed and offer `git restore -- <paths>` or `git stash push -m "debug: <hypothesis>" -- <paths>`; wait for an
  answer.
* In a plan, set `status: blocked` with a one-sentence `blocker` and report.
