#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from common import PROFILE, WRITES, is_agy, is_review_child, read_turn, repo_root, written

KIND = re.compile(r"(?mi)^[\s*_`>]*(new idea|sidetrack|change|bug|question|continue)[\s*_`]*·")
LOCKED = ("new idea", "sidetrack")


def stated_kind(said: str) -> str | None:
    found = KIND.findall(said)
    return found[-1].lower() if found else None


def exempt(tool: str, inputs: dict, root: Path) -> bool:
    raw, added = written(tool, inputs)
    if not raw:
        return True
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    path = path.resolve()
    if root not in path.parents or path == (root / PROFILE).resolve():
        return True
    return path == (root / ".gitignore").resolve() and str(PROFILE) in added


def reason(kind: str | None) -> str | None:
    if kind is None:
        return (
            "subpowers lock: name the message kind in the state line before writing to the repository "
            "(`<kind> · <task> · <step> · <what works>`; kinds: new idea, sidetrack, change, bug, question, continue)."
        )
    if kind in LOCKED:
        return (
            f"subpowers lock: this is a `{kind}` turn, which writes nothing in the repository. Ask the questions and "
            "wait for the user's answer; the session scratchpad stays writable."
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
    if is_review_child():
        return respond(agy, None)
    root = repo_root(payload)
    call = (payload.get("toolCall") or {}) if agy else {}
    tool = call.get("name", "") if agy else payload.get("tool_name", "")
    inputs = (call.get("args") if agy else payload.get("tool_input")) or {}
    transcript = Path(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    if root is None or tool not in WRITES or not transcript.is_file() or exempt(tool, inputs, root.resolve()):
        return respond(agy, None)
    said = read_turn(transcript).said
    if agy and not said.strip():
        return respond(agy, None)
    return respond(agy, reason(stated_kind(said)))


if __name__ == "__main__":
    sys.exit(main())
