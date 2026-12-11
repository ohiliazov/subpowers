---
name: subpowers-explore
description: >
  Use for read-only discovery: how existing code works, where logic lives,
  who calls what, how a flow runs. Writes nothing. Not for: changing code
  (`subpowers-implement`, `subpowers-plan`), defining new behaviour
  (`subpowers-spec`), a failure with an unknown cause (`subpowers-debug`).
  Trigger on: "how does X work", "where is the logic for", "find all usages
  of", "explain the flow".
---

# Explore

<directives>
Goal: an accurate account of what the code does today, cited to `file:line`, so the next decision rests on fact. Not where to patch it and not what it should do: when the question turns into a change, name the skill that takes it and stop.
</directives>

## Steps

1. **Pin the question.** Restate it in one line and say where the answer ends: the datastore, a payload, the rendered
   output.
2. **Trace, don't infer.** Follow the calls through interfaces into their implementations, reading spans, not whole
   files. A name, a comment or a docstring is a claim to check, never evidence.
3. **Hold it against the decisions.** Where a written decision or design covers the surface, report it beside the
   code. A gap between the two is a finding to report, not something to fix.
4. **Observe runtime only when needed.** Run tests, builds or queries only when asked or when reading cannot settle
   it, and then through the contract's `## Inspect`.
5. **Sweep wide through a sub-agent.** More than a handful of files goes to a sub-agent that returns `file:line`
   citations; reread the load-bearing spans yourself.
6. **Answer.** Cite `file:function` for every claim, quote the confusing lines, draw a Mermaid diagram only for a
   complex flow, and mark every inference as one.

## Done when

- The question as asked is answered, every claim cited, inferences marked.
- Nothing in the repository changed (`docs/subpowers/profile.md` excepted).
- Follow-up work the findings point at is named in one line with the skill that would take it, and not started.
