# What each job means

| Job | An item is | Done means |
|---|---|---|
| `implement` | one ticket, plan task or list entry | its acceptance criteria hold, each shown by a test or by looking at it |
| `fix` | one defect | it was reproduced first, its cause is fixed, and a test fails without the fix |
| `design` | one page or component | a local design file covers its states and widths, checked in a browser, following the project's design rules |
| `plan` | one feature or change | a plan file that someone without context can carry out: need, chosen approach and what it costs, small tasks with their checks, what is out of scope |
| `research` | one question, then one plan | findings with sources that were opened, what is still uncertain, and the plan they lead to |
| `full-auto` | the best next improvement | see below |

Plans, designs and research are proposals: write the choices the owner may want to overturn into the file, and log them.

A design lands in the project like code. **A plan, or research with its plan, is committed only when the owner set the
project up for it:** `dir:` under `## Plans` in `.claude/subpowers.md`, or a project rule that says where plans go. Then it
goes there and is shipped. Otherwise the agent leaves it uncommitted in the worktree as `<slug>.md`, and
`autopilot plan <item> <slug>.md` keeps it in `.subpowers/plans/`.

`design`, `plan` and `research` never change the product's code.

## Full auto

Improve what is there. A new feature needs a ticket, plan or word from the owner: put ideas on the `for-you` list.

Look in this order, and take the item that helps the goal most for its size:

1. **Broken:** failing checks, wrong results, errors in logs. Reproduce before fixing.
2. **Consolidate:** the same thing done in several ways. Name the copies, keep one, show the results are equal.
3. **Left over:** work that earlier plans, reviews or suggestions set aside as out of scope and that is still true today.
   Something the owner rejected stays rejected.
4. **Performance:** measure first, on a realistic load. Ship only with numbers from before and after, taken the same way.
5. **Learn:** research an open question the project has written down, and turn it into a plan.

Each item names its evidence before the work starts. When nothing has evidence, say `source empty`. An empty list is a
good result, and invented work is a bad one.
