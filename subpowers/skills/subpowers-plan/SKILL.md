---
name: subpowers-plan
description: >
  Use for work too large for one sitting or one or two files: writes the plan
  to .subpowers/active.md, gets one approval, then works through it and picks
  it up again in a later session. Also takes work from the backlog. Not for:
  1-2 file changes (`subpowers-implement`), an unsettled goal
  (`subpowers-spec`), read-only questions (`subpowers-explore`), only adding
  something to the backlog. Trigger on: "plan this out", "write a plan", "how
  would you approach", "continue", "what's next", "take the next one from the
  backlog".
---

# Plan

<directives>
Goal: the work under way fits in one short file that a session with no context can carry on from, approved once before code moves. Not a document about the work: no ceremony, no history, no second file to keep in step. When a line would not change what someone does next, leave it out.
</directives>

## 1. Start

1. **One at a time.** When `active.md` already holds unfinished work, ask whether to finish it first or set it aside
   (core rules). Never overwrite it.
2. **Take the work** the user names, from their message or the backlog. When they ask what is next, show the backlog and
   recommend one; the choice is theirs. A bullet with a `Plan:` line has its plan already: move that file to `active.md`,
   check that it still fits the code, and delete the line.
3. **Settle what is open** under the core rules. A fuzzy goal goes through `subpowers-spec` first, which writes the top
   of the same file. Work that turns out to be 1-2 files needs no plan: do it with `subpowers-implement`.
4. **Read before writing:** the real files, interfaces and callers, the design, and every written decision it touches.

## 2. Write `active.md`

```markdown
# <Feature>

Backlog: <the bullet this came from, word for word, or omit the line>
Status: draft

<The goal in one or two sentences: who gains what. The approach in one or two more.>

## Done when

- <something a command or a person can check>

## Tasks

- [ ] <what works after it>: <files>. Check: `<exact command>`
- [ ] <next one>

## Notes

- <a decision, assumption or dead end the next session must know, dated>
```

* Every task leaves the project working and can be checked. Its first line is unique and says enough to act on; details
  go on indented lines below it. No placeholder in a command.
* The order of the tasks is the order of work.
* A design is pointed at, never paraphrased. A task that builds part of one compares side by side at its end.
* **Get it approved** once, goal and tasks together, by the user's own message. The chat gets the goal and the task lines.
  Then write `Status: approved <date>`. A rejected plan is changed in the file and shown again.

## 3. Work through it

1. Take the first `[ ]` task and do it with `subpowers-implement`. Tick it when its check has passed, before the next one.
2. Use sub-agents only for tasks that share no file and are worth a cold start. A sub-agent never edits `active.md`, and
   its report is a claim: read its diff and run its checks again.
3. A task the owner drops becomes `[~]` with the reason. A changed approach changes the open tasks, with one line under
   `## Notes`; ask first when it changes the goal or what the user gets.
4. When something only the user can settle stops the work, write `Status: blocked: <why>` and say so. Only their word
   lifts it; "continue" alone does not.

## 4. Carry on in a new session

Read `active.md`, check its last ticked task against `git log` and the tree, and go on at the first `[ ]`. Do not redo
ticked tasks. Without an `active.md`, say so and show the backlog. Never pick work yourself.

## 5. Finish

When no `[ ]` is left and `subpowers-check` has shown every line of `## Done when`:

1. When the contract's `## Plans` names a folder in `dir:`, save the plan there as `YYYY-MM-DD-<slug>.md`, to be committed with the
   work. Without it nothing is saved: the commits say what was done.
2. Delete the backlog bullet named in `Backlog:`, with its indented lines.
3. Delete `active.md`.

## Done when

- The user approved the plan before code moved.
- `active.md` matches reality after every task, or is gone because the work is finished.
- A finished feature is no longer in the backlog, and no plan was committed unless the contract says where.
