#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import CONTRACT, repo_root

PROFILE = Path("docs/subpowers/profile.md")
SETTINGS = Path("docs/subpowers/settings.md")
MANIFEST = Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json"


def version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text))


def read(path: Path) -> str:
    return path.read_text() if path.is_file() else ""


def value(text: str, key: str) -> str | None:
    found = re.search(rf"^(?:- )?`?{key}:`?\s*`?([^`\n]+?)`?\s*$", text, re.MULTILINE)
    return found.group(1) if found else None


def ask(pilot: str | None, running: str) -> str:
    if pilot:
        lead = (
            f"subpowers updated to {running}: before anything else, ask the user whether `{pilot}` still pilots this "
            f"work; a `keep` reply confirms it, any other answer replaces the `pilot:` line in {PROFILE}."
        )
    else:
        lead = (
            f"subpowers {running}: before anything else, ask the user for a name, handle or email (any one) to record "
            f"who pilots this work; unattended, use `unknown (unattended)`. Write `pilot: <value>` as the single line "
            f"of {PROFILE} and add {PROFILE} to .gitignore."
        )
    return (
        f"{lead} Then write {SETTINGS} (committed) as the single line - `plugin:` `{running}`. These writes are "
        "allowed in read-only skills. Then carry on with the request. Every subpowers artifact copies the pilot into "
        "its `pilot` field."
    )


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    root = repo_root(payload)
    if root is None:
        return 0
    if not ((root / CONTRACT).is_file() or (root / "docs" / "subpowers").is_dir()):
        return 0
    running = json.loads(MANIFEST.read_text())["version"]
    pilot = value(read(root / PROFILE), "pilot")
    settings = read(root / SETTINGS)
    if pilot and version(value(settings, "plugin") or "") >= version(running):
        return 0
    context = ask(pilot, running)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
