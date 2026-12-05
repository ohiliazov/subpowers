---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# Guard tool list duplicated between guard.py and hooks.json

**Where:** `subpowers/hooks/guard.py` `WATCHED`, `subpowers/hooks/hooks.json` matchers

**Why:** Two copies of `Bash|Read|Grep|Glob` can drift.

**Proposed change:** Have `scripts/validate.py` assert `WATCHED` equals the hooks.json matcher.
