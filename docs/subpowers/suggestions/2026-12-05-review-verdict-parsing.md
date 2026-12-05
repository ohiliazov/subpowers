---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# Judge output parsing can crash or mark a tree reviewed on a garbled verdict

**Where:** `subpowers/hooks/review.py` `verdict` and the judge `except`

**Why:** A list or odd JSON raises AttributeError/KeyError outside the caught set; an empty `{}` verdict counts as clean and records the tree as reviewed.

**Proposed change:** Catch all errors around the judge call; record the tree only when the verdict has an `ok` key.
