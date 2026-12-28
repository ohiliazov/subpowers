"""What the hooks share: reading the event, finding the run it belongs to, and answering."""

import json
import os
import sys
from pathlib import Path

import state


def event():
    data = json.loads(sys.stdin.read() or "{}")
    return data if isinstance(data, dict) else {}


def reply(data):
    print(json.dumps(data))


def context(name, text):
    reply({"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}})


def nearby(payload):
    """The project the session stands in, if it has ever used autopilot."""
    for folder in (payload.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")):
        if not folder or not Path(folder).is_dir():
            continue
        try:
            root = state.main_checkout(folder)
        except state.Problem:
            continue
        if (root / state.FOLDER / "run.json").exists():
            return root
    return None


def own(payload):
    """The project whose run this session holds."""
    root = state.project_of(payload.get("session_id"))
    return root if root and root.is_dir() else None
