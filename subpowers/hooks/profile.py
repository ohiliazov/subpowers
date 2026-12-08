#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import contract, has_contract, is_agy, is_review_child, repo_root
from guard import stray_warning

PROFILE = Path("docs/subpowers/profile.md")
PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def manifest_version() -> str:
    for path in (PLUGIN_ROOT / "plugin.json", PLUGIN_ROOT / ".claude-plugin" / "plugin.json"):
        if path.is_file():
            return json.loads(path.read_text())["version"]
    return "0.0.0"


def version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text))


def read(path: Path) -> str:
    return path.read_text() if path.is_file() else ""


def value(text: str, key: str) -> str | None:
    found = re.search(rf"^{key}:\s*(.+?)\s*$", text, re.MULTILINE)
    return found.group(1) if found else None


def ask(pilot: str | None, running: str) -> str:
    if pilot:
        lead = (
            f"subpowers updated to {running}: before anything else, ask the user whether `{pilot}` still pilots this "
            f"work; a `keep` reply confirms it, any other answer replaces the pilot line."
        )
    else:
        lead = (
            f"subpowers {running}: before anything else, ask the user for a name, handle or email (any one) to record "
            f"who pilots this work; unattended, use `unknown (unattended)`. Add {PROFILE} to .gitignore."
        )
    return (
        f"{lead} Then write {PROFILE} as exactly two lines, no backticks: pilot: <value> and plugin: {running}. "
        "This write is allowed in read-only skills. Then carry on with the request. Every subpowers artifact copies the pilot into "
        "its `pilot` field."
    )


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    agy = is_agy(payload)
    if is_review_child() or (agy and payload.get("invocationNum", 0) != 0):
        if agy:
            print("{}")
        return 0
    root = repo_root(payload)
    if root is None:
        if agy:
            print("{}")
        return 0
    messages: list[str] = []
    if has_contract(root) or (root / "docs" / "subpowers").is_dir():
        running = manifest_version()
        profile = read(root / PROFILE)
        pilot = value(profile, "pilot")
        if not (pilot and version(value(profile, "plugin") or "") >= version(running)):
            messages.append(ask(pilot, running))
    if agy:
        session = payload.get("conversationId") or ""
        if warning := stray_warning(session, contract(root), agy=True):
            messages.append(warning)
        if messages:
            print(
                json.dumps(
                    {
                        "injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(messages)}}],
                        "terminationBehavior": "",
                    }
                )
            )
        else:
            print("{}")
        return 0
    if messages:
        print(
            json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": messages[0]}})
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
