---
kind: suggestion
status: accepted
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-09
---

# Edit-free turns are never reviewed

**Where:** `subpowers/hooks/review.py` tree-change skip (agreed in the 3.0 spec)

**Why:** Most CLAUDE.md rules concern messages (grilling format, reply shape); a turn that edits nothing is now never judged.

**Proposed change:** Key the skip on tree fingerprint plus the last assistant message id, so each new turn with new text is judged once, or keep as is and say so in the template.
