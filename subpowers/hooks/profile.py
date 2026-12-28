#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import (
    FOLDER,
    OLD_PROFILE,
    PROFILE,
    SETTINGS,
    contract,
    git,
    is_agy,
    main_checkout,
    prepare,
    profile_value,
    render_core,
    repo_root,
)
from guard import stray_warning

DECISIONS = (Path("docs/decisions"), Path("docs/subpowers/decisions"))
MIGRATED = {**SETTINGS, "reply": "adhd"}
TITLE = re.compile(r"^# +(.+?)\s*$", re.MULTILINE)
TITLE_LENGTH = 100


def move_profile(main: Path) -> None:
    """Before 6.0 the settings were in `docs/subpowers/`. A copy that git tracks is the owner's to delete."""
    old, new = main / OLD_PROFILE, main / PROFILE
    if new.exists() or not old.is_file():
        return
    prepare(main)
    new.write_text(old.read_text())
    if not git(main, "ls-files", "--", str(OLD_PROFILE)):
        old.unlink()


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


def work_context(main: Path) -> str:
    folder = main / FOLDER
    text = f"Subpowers files of this repo: `{folder}/`."
    active = folder / "active.md"
    if active.is_file():
        title = TITLE.search(active.read_text(errors="replace"))
        named = f" ({title.group(1)[:TITLE_LENGTH]})" if title else ""
        text += f" Work is under way in `active.md`{named}: read it before starting or continuing work."
    if (folder / "backlog.md").is_file():
        text += " `backlog.md` holds what the owner has in mind."
    return text


def decision_context(root: Path, main: Path) -> str | None:
    private = main / FOLDER / "decisions"
    sources = [private] if private.is_dir() else []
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
    if agy and payload.get("invocationNum", 0) != 0:
        print("{}")
        return 0
    root = repo_root(payload)
    messages: list[str] = []
    if root is not None:
        main = main_checkout(root)
        move_profile(main)
        if (main / PROFILE).is_file() and (added := fill_settings(main / PROFILE)):
            messages.append(settings_note(added))
        messages.append(work_context(main))
        if decisions := decision_context(root, main):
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
