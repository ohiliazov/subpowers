---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# Review rule-file walk escapes $HOME

**Where:** `subpowers/hooks/review.py` `rule_files`

**Why:** A repo outside $HOME walks to `/`, adding unrelated ancestor CLAUDE.md files.

**Proposed change:** Walk parents only while `home` is an ancestor of the repo root.
