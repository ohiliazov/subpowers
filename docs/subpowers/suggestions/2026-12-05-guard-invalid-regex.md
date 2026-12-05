---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# A contract guard with an invalid regex crashes the guard hook

**Where:** `subpowers/hooks/guard.py` `matching` and `unreachable`

**Why:** `re.fullmatch`/`re.search` on contract regexes are unguarded; one typo makes every call traceback, so all guards, defaults included, stop working.

**Proposed change:** Compile each regex in `parse`; drop invalid guards and name them in the once-per-session warning.
