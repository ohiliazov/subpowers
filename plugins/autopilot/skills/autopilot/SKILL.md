---
name: autopilot
description: >
  Runs a goal without the user until a stop condition they agreed to is met: asks what they want, gets one contract
  approved, then works item by item with a fresh agent and worktree for each. Use when the user wants unattended or
  non-stop work, such as going through a backlog, tickets or plans, fixing issues, designing pages, research into a
  plan, or full auto, and to resume, check or stop such a run. Not for: one task done together in this conversation.
argument-hint: "[goal | status | resume | stop]"
---

# Autopilot

Goal: the owner hands over once, and comes back to finished, checked work and a report they can trust.

The nearest wrong results: asking them again halfway, calling something done that was not checked, and inventing work to
look busy.

In every command below, `autopilot` stands for `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/autopilot.py"`, run from the
project. Write that out each time: a variable, alias or function in its place is denied. This session's id is `${CLAUDE_SESSION_ID}`. The script holds the state and decides when the run is over. What you
think about that does not count, and neither does what an agent reports.

The request: $ARGUMENTS

- `status`: run `autopilot status`, answer in a few lines and end there.
- `stop`: when the owner typed exactly that, a hook has already ended the run. Report what it says.
- `resume`, or a run this session holds: `autopilot resume --session ${CLAUDE_SESSION_ID}`, then go on at step 4.
- anything else: start at step 1.

## 1. Find out what they want

Look up every fact yourself: the checks and the sources, as `references/setup.md` says, and the state of the project. A
project needs no setup beforehand, so never send the owner to one: the first `draft` makes the private state folder. Then
settle with the owner only what is theirs, in one message, with a recommendation for each. Skip what
their request already answers:

- **Goal and job:** implement planned work, fix issues, design pages, plan, research into a plan, or full auto.
- **Source:** their backlog, the plan under way, Jira, a text file in or outside the repository, issues, existing plans,
  or its own findings. When `.subpowers/active.md` or `.subpowers/backlog.md` has open work, recommend that, in this order.
- **Stop:** a command that passes when the goal is met, no work left, a number of items, or hours. Recommend a limit for
  full auto. Two more always apply: several items in a row without a result, and nothing left but what waits for them.
- **Beyond this computer:** nothing by default. They may allow pushing the default branch, pull requests or Jira updates.

A goal nobody could check ("make it better") is not ready. Turn it into something observable first.

## 2. Draft the contract

```bash
autopilot draft <<'JSON'
{
  "goal": "Every open ticket in SHOP labelled checkout works as its ticket says",
  "job": "implement",
  "source": {"kind": "jira", "location": "project = SHOP AND labels = checkout AND status = 'To Do'"},
  "checks": ["npm ci", "npm test", "npm run build"],
  "allowed": [],
  "stop": {"goal_check": null, "source_empty": true, "max_items": 10, "max_hours": 6, "no_progress_items": 3}
}
JSON
```

`job`: implement, fix, design, plan, research, full-auto. `source.kind`: backlog, active, jira, file, issues, plans,
findings. `backlog` and `active` are `.subpowers/backlog.md` and `.subpowers/active.md` and take no location.
`allowed`: push, pull-request, jira-update. Checks run in order on every item's commit, in a fresh worktree outside the
project: nothing that is installed or ignored in the project is there, so a needed install comes first. `base` may name
the local branch that finished work goes to. Without it the default branch is used, and `draft` shows which one that is.

## 3. Get it approved

Run the `approve` line that `draft` printed, alone, with `--session ${CLAUDE_SESSION_ID}`. The owner sees the contract in a
permission prompt, and their click is the approval. If they decline, ask what to change and draft again. Never look for
another way in.

## 4. Work until the script says it is over

Nobody is watching from here on. Never ask and never wait: decide, and `autopilot log "<decision>: <why>"` whatever the
owner might have decided otherwise. What only they can do goes to `autopilot for-you "<what and where>"`.

1. `autopilot baseline`, once. If the starting point fails its checks, fixing that becomes the first item.
2. **Fill the list.** Read the source as `references/sources.md` says, and `autopilot add "<title>" --ref <ticket or
   line>` what serves the goal, best first. For `backlog` and `active`, `--ref` is the entry's first line, word for word. An item is something one agent can finish and verify. Split what is larger.
3. `autopilot next` opens the item's worktree.
4. **Give it to a fresh agent** (general-purpose) with the brief in `references/worker.md` filled in, and what
   `references/jobs.md` says about this job. One item at a time.
5. **Judge the result yourself.** Read the diff against the item and the goal. An agent's report is a claim. Send it back
   with what is wrong, at most twice, then give up on the item.
6. Close it:
   - `autopilot check <item>` runs the checks on the commit. Run it in the background if it may take more than ten
     minutes. Fix what fails in the worktree. If it names files that git ignores and that matter, move them to a place
     git keeps before you go on: closing the item deletes them.
   - `autopilot ship <item> --evidence "<what was seen working, and how>"` lands it.
   - `autopilot plan <item> <file> --evidence "<why it can be carried out>"` closes an item with a plan that is not
     committed, as `references/jobs.md` says. It needs no `check`.
   - `autopilot block <item> --needs "<what only the owner can do>"` or `autopilot fail <item> --reason "<why>"` keep its
     work on a branch.
7. When the list is empty, read the source again. Add what is new, or say `autopilot source empty`. If it cannot be read,
   `autopilot source unreachable --note "<the error>"`.

Every command ends with what comes next. When you stop too early, a hook sends you back with the next step.

**Allowed outside actions** come after `ship`, never before: `git push <remote> <default branch>`, or for pull requests
`git push <remote> <the branch that ship names>` and `gh pr create --head <that branch>`. That branch also holds the items
shipped before it, so say in the pull request which earlier one it builds on. With Jira updates allowed, move the ticket and leave one
comment saying what was done. A hook denies the rest. Do not look for a way around it: use `for-you`.

**Work that nobody asked for** is not an item. If you notice some that matters, put it on the `for-you` list. In full auto,
`references/jobs.md` says what counts.

**Waiting:** let a long command finish in the foreground or as a background command, and stop servers you no longer need.
Ending your turn six times without any item getting further ends the run.

**The owner writes during a run:** answer them, take a correction into account, and go on. Only the contract changes the
goal, and only a new approval changes the contract.

## 5. Report

When the run is over the script writes a report. Read it, check that it matches what you saw, and tell the owner in under
150 words: why it stopped, what shipped, what waits for them, and where the report is.

## Done when

- A stop condition of the contract was met, as the script says, or the owner stopped it.
- Every item is shipped with evidence, blocked with what it needs, or given up with a reason.
- The owner was asked for nothing after the approval.
