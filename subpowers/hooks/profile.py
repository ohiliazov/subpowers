#!/usr/bin/env python3
from __future__ import annotations

import json
import sys

from common import CONTRACT, repo_root

PROFILE = "docs/subpowers/profile.md"
ASK = (
    f"subpowers: no pilot profile at {PROFILE}. Before anything else, ask the user for a name, handle or email "
    f"(any one) to record who piloted this work; if no one can answer, use `unknown (unattended)`. Write the single "
    f"line `pilot: <value>` to {PROFILE}, add {PROFILE} to .gitignore, and carry on with the request. This write is "
    "allowed in read-only skills. Every subpowers artifact copies <value> into its `pilot` field."
)


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    root = repo_root(payload)
    if root is None or (root / PROFILE).is_file():
        return 0
    if not ((root / CONTRACT).is_file() or (root / "docs" / "subpowers").is_dir()):
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ASK}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
