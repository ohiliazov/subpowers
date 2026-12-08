---
name: subpowers-explore
description: >
  Use for read-only discovery, architectural tracing, or answering questions
  about existing code. Trigger on: "how does X work", "where is the logic
  for", "find all usages of", "explain the flow". Read-only: no disk writes,
  no code modification.
---

# Explore

<directives>
Report what the code does today. Change nothing. Written decisions first (`subpowers-spec` Step 2): where one covers the question, report it beside the code.
</directives>

## 1. Read-only

No writes, no specs, no plans, no code changes, no test or build runs unless asked to observe runtime state. When the
question turns into a change, route to `subpowers-spec`, `subpowers-plan` or `subpowers-implement`.

## 2. Investigation

* **Trace, don't infer:** follow the call stack through interfaces into implementations, reading spans, not whole
  files. Names are not evidence.
* **Boundaries:** state where the logic starts and where it ends (datastore, payload, render).
* **Sweeps:** more than a handful of files goes to a sub-agent that returns `file:line` citations; read the
  load-bearing spans yourself.

## 3. Output

Cite `file:function` for every claim, quote the confusing lines, and draw a Mermaid diagram only for a complex flow.
Stop when answered; name follow-up work in one line only when the findings point at it.
