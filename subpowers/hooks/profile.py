#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import (
    PROFILE,
    SETTINGS,
    contract,
    has_contract,
    is_agy,
    is_review_child,
    profile_value,
    render_core,
    repo_root,
)
from guard import stray_warning

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
DECISIONS = (Path("docs/decisions"), Path("docs/subpowers/decisions"))
MIGRATED = {**SETTINGS, "reply": "adhd"}


def manifest_version() -> str:
    for path in (PLUGIN_ROOT / "plugin.json", PLUGIN_ROOT / ".claude-plugin" / "plugin.json"):
        if path.is_file():
            return json.loads(path.read_text())["version"]
    return "0.0.0"


def version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text))


def read(path: Path) -> str:
    return path.read_text() if path.is_file() else ""


def ask(pilot: str | None, running: str) -> str:
    if pilot:
        return (
            f"subpowers updated to {running}: before anything else, ask the user whether `{pilot}` still pilots this "
            f"work; a `keep` reply confirms it, any other answer replaces the pilot line. Then set the plugin line of "
            f"{PROFILE} to plugin: {running} and leave its other lines as they are. This write is allowed in "
            "read-only skills and in any message kind. Then carry on with the request."
        )
    lines = ", ".join(f"{key}: {value}" for key, value in SETTINGS.items())
    return (
        f"subpowers {running}: before anything else, ask the user for a name, handle or email (any one) to record "
        f"who pilots this work; unattended, use `unknown (unattended)`. Add {PROFILE} to .gitignore. Then write "
        f"{PROFILE} with one line each, no backticks: pilot: <value>, plugin: {running}, {lines}. This write is "
        "allowed in read-only skills and in any message kind. Then carry on with the request. Every subpowers "
        "artifact copies the pilot into its `pilot` field."
    )


def fill_settings(path: Path) -> list[str]:
    text = path.read_text()
    missing = [f"{key}: {value}" for key, value in MIGRATED.items() if profile_value(text, key) is None]
    if missing:
        path.write_text(text + ("" if text.endswith("\n") or not text else "\n") + "\n".join(missing) + "\n")
    return missing


def settings_note(added: list[str]) -> str:
    return (
        f"subpowers added {', '.join(added)} to {PROFILE}. Tell the user once, in one line, that reply, language and "
        "questions are set there (reply: adhd or plain; questions: 1 to 3)."
    )


def decision_context(root: Path) -> str | None:
    sources = []
    for folder in DECISIONS:
        index = folder / "README.md"
        if (root / index).is_file():
            sources.append(index)
        elif (root / folder).is_dir():
            sources.append(folder)
    if not sources:
        return None
    locations = ", ".join(f"`{source}`" for source in sources)
    return (
        f"This repo's written decisions: {locations}. Read the records a message touches before acting on it, as the "
        "core rule on written decisions says."
    )


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    agy = is_agy(payload)
    if is_review_child() or (agy and payload.get("invocationNum", 0) != 0):
        if agy:
            print("{}")
        return 0
    root = repo_root(payload)
    messages: list[str] = []
    if root is not None and (has_contract(root) or (root / "docs" / "subpowers").is_dir()):
        running = manifest_version()
        if (root / PROFILE).is_file() and (added := fill_settings(root / PROFILE)):
            messages.append(settings_note(added))
        profile = read(root / PROFILE)
        pilot = profile_value(profile, "pilot")
        if not (pilot and version(profile_value(profile, "plugin") or "") >= version(running)):
            messages.append(ask(pilot, running))
        if decisions := decision_context(root):
            messages.append(decisions)
    messages.insert(0, render_core(root))
    if agy:
        session = payload.get("conversationId") or ""
        if root is not None and (warning := stray_warning(session, contract(root), agy=True)):
            messages.append(warning)
        print(
            json.dumps(
                {
                    "injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(messages)}}],
                    "terminationBehavior": "",
                }
            )
        )
        return 0
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": "\n\n".join(messages),
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
