---
kind: suggestion
status: open
pilot: ohiliazov
from: docs/subpowers/audits/2026-12-05-subpowers-3-phase-close.md
updated: 2026-12-05
---

# The tree is fingerprinted twice per Stop

**Where:** `subpowers/hooks/common.py` `fingerprint`, called by gate and review

**Why:** Each call runs `git add -A` into a temp index; slow on large repos.

**Proposed change:** Cache the fingerprint per Stop in `.git/subpowers/`, keyed by session and the real index mtime.
