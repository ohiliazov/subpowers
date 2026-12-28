#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import FOLDER, WRITES, is_agy, main_checkout, prepare, repo_root, said, written

KIND = re.compile(r"(?mi)^[\s*_`>]*(new idea|sidetrack|change|bug|question|continue)[\s*_`]*·")
LOCKED = ("new idea", "sidetrack")


def stated_kind(text: str) -> str | None:
    found = KIND.findall(text)
    return found[-1].lower() if found else None


def target(tool: str, inputs: dict, root: Path) -> Path | None:
    raw, _ = written(tool, inputs)
    return (root / raw).resolve() if raw else None


def misplaced(path: Path, root: Path, main: Path) -> str | None:
    if root == main or root / FOLDER not in path.parents:
        return None
    return (
        f"subpowers lock: this is a linked worktree, and what is written here goes when it does. The backlog and the "
        f"active work are in {main / FOLDER}."
    )


def reason(kind: str | None) -> str | None:
    if kind is None:
        return (
            "subpowers lock: name the message kind in the state line before writing to the repository "
            "(`<kind> · <task> · <step> · <what works>`; kinds: new idea, sidetrack, change, bug, question, continue)."
        )
    if kind in LOCKED:
        return (
            f"subpowers lock: this is a `{kind}` turn, which writes nothing in the repository. Ask the questions and "
            "wait for the user's answer; the session scratchpad and .subpowers/ stay writable."
        )
    return None


def respond(agy: bool, denial: str | None) -> int:
    if agy:
        print(json.dumps({"decision": "deny", "reason": denial} if denial else {"decision": "allow"}))
    elif denial:
        decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": denial}
        print(json.dumps({"hookSpecificOutput": decision}))
    return 0


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    agy = is_agy(payload)
    root = repo_root(payload)
    call = (payload.get("toolCall") or {}) if agy else {}
    tool = call.get("name", "") if agy else payload.get("tool_name", "")
    inputs = (call.get("args") if agy else payload.get("tool_input")) or {}
    transcript = Path(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    if root is None or tool not in WRITES:
        return respond(agy, None)
    root, main = root.resolve(), main_checkout(root).resolve()
    path = target(tool, inputs, root)
    if path is None:
        return respond(agy, None)
    if main / FOLDER in path.parents:
        prepare(main)
        return respond(agy, None)
    if denial := misplaced(path, root, main):
        return respond(agy, denial)
    if root not in path.parents or not transcript.is_file():
        return respond(agy, None)
    text = said(transcript)
    if agy and not text.strip():
        return respond(agy, None)
    return respond(agy, reason(stated_kind(text)))


if __name__ == "__main__":
    sys.exit(main())
