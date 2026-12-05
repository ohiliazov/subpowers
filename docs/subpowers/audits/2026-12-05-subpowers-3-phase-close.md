---
kind: audit
status: recorded
pilot: ohiliazov
updated: 2026-12-05
---

# Subpowers 3.0 phase-close review

Reviewer: sub-agent on `git diff HEAD`, given the project rules and none of the author's reasoning.

| # | Rank | Finding | Outcome |
|---|------|---------|---------|
| 1 | Critical | Template shipped a live `dir: none` bullet, silently opting every copy out of plans | fixed: opt-out moved to prose; test on the shipped template |
| 2 | Important | Opt-out regex rejected the `` `dir: none` `` spelling the skills use | fixed: three spellings accepted, tested |
| 3 | Important | Profile hook fired in repos without subpowers and ignored unattended runs | fixed: needs a contract or `docs/subpowers/`; unattended fallback in the ask |
| 4 | Important | Profile file format stated differently in hook and plan §2 | fixed: plan §2 names the single `pilot: <value>` line |
| 5 | Important | Invalid contract regex crashes the guard | suggestion `2026-12-05-guard-invalid-regex` |
| 6 | Important | Exit-0 warnings invisible | suggestion `2026-12-05-exit-zero-warnings` |
| 7 | Important | Verdict parsing gaps | suggestion `2026-12-05-review-verdict-parsing` |
| 8 | Important | Edit-free turns never reviewed | suggestion `2026-12-05-review-chat-only-turns` |
| 9 | Important | Spec routing ignored `dir: none` | fixed in spec §5 |
| 10 | Important | "Companion files" undefined in plan §8 | fixed: dropped; only the plan file moves, so audit links stay valid |
| 11 | Minor | `archived()` name inverted | fixed: `keeps_plans` |
| 12 | Minor | `WATCHED` duplicates the matcher | suggestion `2026-12-05-watched-tools-drift` |
| 13 | Minor | Fingerprint computed twice per Stop | suggestion `2026-12-05-double-fingerprint` |
| 14 | Minor | Rule-file walk escapes $HOME | suggestion `2026-12-05-ancestor-claude-md-walk` |
| 15 | Minor | `audits/` cited without the layout reference | fixed: both cite `subpowers-plan` §2 |
