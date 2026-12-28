---
kind: decision
status: active
updated: 2026-12-28
---

# One backlog and one active plan, out of git

The owner: "currently subpowers plugin has a lot of handoffs and plans, and it started to look like superpowers, but i don't
want it to do that. instead, I want simple backlog file with features in mind of the owner, active work file (e.g. current
plan). the backlog removes the lines after completion. the backlog and active work should be possible to be used with
autopilot plugin. so effectively there should be a `.subpowers` gitignored folder in a repo, which holds all necessary data
to work with. plans should be committed ONLY if user set it up like that".

- `.subpowers/` in the main checkout holds `backlog.md`, `active.md`, waiting `plans/`, `decisions/`, `design/` and
  `profile.md`. It carries its own `.gitignore`.
- Suggestion files, audits, plan archives, state blocks and the pilot are gone. Nothing replaces them.
- A finished plan is deleted, or committed to the folder that `dir:` names under the contract's `## Plans`.
- Autopilot has the sources `backlog` and `active`. Its script, not an agent, deletes bullets and ticks tasks, and only for
  work that shipped.
- What this costs: git has no copy of the folder, so it is not on another computer and goes when the checkout is deleted.

Chosen without asking: autopilot's own run state stays in `.autopilot/`; decisions and designs that a project already keeps
in `docs/subpowers/` stay there; `subpowers-spec` stays a skill, and writes the top of `active.md`.
