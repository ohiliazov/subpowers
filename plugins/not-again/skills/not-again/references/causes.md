# Causes

Use this after the patterns are counted. Start from the trigger, find the likely causes, then look for the evidence that
separates them. The first explanation that fits is often not the right one.

| Cause | Signs | How to tell | Change that fits |
|---|---|---|---|
| **Never loaded**: the instruction was not in front of the agent | Missed from the first turn, in some folders or clients only | The session started outside the file's folder, the import path is broken, the other client reads a different file, or the skill was never invoked | Fix the path, import or skill description. Leave the wording. |
| **Lost on the way**: loaded, then crowded out | Early turns pass, late turns miss | Misses gather after long tool output or a context summary | Shorter sessions, a written plan or state file, or a hook that repeats the rule when it matters |
| **Contradicted**: two instructions pull apart | Follows one and breaks the other, or alternates | Find both lines. A skill, hook or user-level file can hold the second. | Delete or scope one of them |
| **Vague**: no visible act defines it | Different readings in different sessions | Two people would score the same moment differently | Rewrite as trigger plus action |
| **Buried**: clear, but one of too many | Many rules missed a little, none a lot | The file is long, or the rule sits under an unrelated heading | Cut the file. Move the rule to where its trigger is. |
| **Unenforced**: clear, loaded, still skipped under pressure | Missed near the end of a task, or after a second edit | Passes in simple turns, misses when a step repeats or something failed | Hook, permission or CI check |
| **Open request**: the request left a choice the agent filled in | The correction adds information the request did not hold | The first correction starts with something new, not a repeat | A habit for the user (name the goal, the limit, what to leave alone) or a rule to ask in that situation |
| **Changed mind**: the goal moved | The user reverses an earlier choice | The agent did what was asked at the time | Usually none. Agree on the outcome before large work. |
| **Missing means**: the agent could not do it | Workarounds, repeated tool errors, partial checks | A command is absent, access is denied, or tests need a service that is off | Fix the environment or document the command |
| **Model or version**: behaviour moved with an update | A sharp change on a date with no rule change | The session list shows a new model or client version on that date | Note it. Measure again before changing rules. |

## Where each group usually points

- **Dropped:** a rule that is unloaded, vague or unenforced, a request with several parts, or missing means.
- **Added, unwanted:** an open request, or a rule on scope that is vague or absent.
- **Left alone, should have spoken up:** no instruction to report problems outside the task, or one that says to stay brief.
- **Delivered, added and helpful, rightly held back:** find what made these work before changing anything near it.

## Telling close ones apart

- **Never loaded or unenforced?** If the agent quoted or followed the rule anywhere in the session, it was loaded.
- **Lost or unenforced?** Compare turn numbers. Misses spread evenly are not about length.
- **Vague or open request?** Would a better rule have prevented it for any user, or only a better request this time?
- **Agent or user?** If the correction repeats what the request or rules already said, look at the agent's side. If it adds
  something new, look at the request.

## Reading more into it than is there

- A cause that explains the misses but not the passes is incomplete.
- Two things that happen together may both come from a third, such as large tasks.
- Few sessions, one kind of work or one bad day limit what can be said. Say so and lower the confidence.
- An agent's own account of why it did something is not evidence of the cause.
