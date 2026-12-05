---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# Exit-0 hook warnings never reach the user

**Where:** `subpowers/hooks/gate.py` still-failing message, `subpowers/hooks/review.py` review-not-run message

**Why:** Claude Code hides stderr on exit 0, so the README's "allowed with a warning" and "review not run" warnings are invisible.

**Proposed change:** Emit `{"systemMessage": ...}` on stdout for exit-0 warnings, as `guard.py` does.
