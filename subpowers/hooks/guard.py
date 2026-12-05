#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

from common import contract, repo_root, section

RULE = re.compile(r"^\s*[-*]\s+(deny|ask|allow)\s+`([^`]+)`\s+`([^`]+)`\s+(?:—|--?)\s+(.+?)\s*$")
PLACEHOLDER = re.compile(r"<[^>]*>")
BULLET = re.compile(r"^\s*[-*]\s+\S")
STRAY_PREVIEW = 60
DEFAULTS = Path(__file__).resolve().parent / "guards.md"
OPT_OUT = re.compile(r"^\s*[-*]\s+`?dir:`?\s*`?none`?\s*$", re.MULTILINE)
ARCHIVE = r"docs/subpowers/plans/archive"
WATCHED = ("Bash", "Read", "Grep", "Glob")


class Guard(NamedTuple):
    decision: str
    tool: str
    pattern: str
    reason: str


def parse(text: str) -> list[Guard]:
    parsed = [Guard(*match.groups()) for line in text.splitlines() if (match := RULE.match(line))]
    return [guard for guard in parsed if not PLACEHOLDER.fullmatch(guard.tool)]


def keeps_plans(text: str) -> bool:
    return not OPT_OUT.search(section(text, "Plans") or "")


def defaults(text: str) -> list[Guard]:
    rules = parse(DEFAULTS.read_text())
    return rules if keeps_plans(text) else [guard for guard in rules if ARCHIVE not in guard.pattern]


def guards(text: str) -> list[Guard]:
    return parse(section(text, "Guards") or "") + defaults(text)


def strays(text: str) -> list[str]:
    lines = (section(text, "Guards") or "").splitlines()
    return [line.strip()[2:] for line in lines if BULLET.match(line) and not RULE.match(line)]


def unreachable(text: str) -> list[str]:
    return [
        f"{guard.decision} `{guard.tool}`"
        for guard in parse(section(text, "Guards") or "")
        if not any(re.fullmatch(guard.tool, tool) for tool in WATCHED)
    ]


def matching(rules: list[Guard], tool: str, inputs: dict) -> Guard | None:
    flat = json.dumps(inputs, ensure_ascii=False)
    for guard in rules:
        if re.fullmatch(guard.tool, tool) and re.search(guard.pattern, flat):
            return guard
    return None


def state(session: str, suffix: str) -> Path:
    base = Path(os.environ.get("SUBPOWERS_STATE_DIR") or Path(tempfile.gettempdir()) / "subpowers-approvals")
    return base / f"{re.sub(r'[^A-Za-z0-9_-]', '_', session)}{suffix}"


def approvals(session: str) -> Path:
    return state(session, ".json")


def approved(session: str) -> set[str]:
    path = approvals(session)
    return set(json.loads(path.read_text())) if session and path.is_file() else set()


def remember(session: str, guard: Guard) -> None:
    path = approvals(session)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(approved(session) | {guard.pattern})))


def stray_warning(session: str, text: str) -> str | None:
    found, unseen = strays(text), unreachable(text)
    marker = state(session, ".warned")
    if not (found or unseen) or not session or marker.exists():
        return None
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()
    parts = ["subpowers guard: .claude/subpowers.md ## Guards"]
    if found:
        previews = "; ".join(
            f"«{line[:STRAY_PREVIEW]}…»" if len(line) > STRAY_PREVIEW else f"«{line}»" for line in found
        )
        parts.append(
            f"has bullets the hook cannot read, so they guard nothing: {previews}. A guard is "
            "`- <deny|ask|allow> `<tool regex>` `<input regex>` — <reason>`; a rule that needs judgment belongs in a "
            "file listed under ## Review."
        )
    if unseen:
        parts.append(
            f"has guards on tools the hook never sees, so they guard nothing: {'; '.join(unseen)}. The hook runs "
            f"only for {'|'.join(WATCHED)}."
        )
    return " ".join(parts)


def decide(guard: Guard | None, session: str) -> dict | None:
    if guard is None or guard.decision == "allow":
        return None
    if guard.decision == "ask" and guard.pattern in approved(session):
        return {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": f"subpowers guard: approved earlier this session ({guard.reason})",
        }
    return {
        "hookEventName": "PreToolUse",
        "permissionDecision": guard.decision,
        "permissionDecisionReason": f"subpowers guard: {guard.reason}",
    }


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    root = repo_root(payload)
    if root is None:
        return 0
    text = contract(root)
    guard = matching(guards(text), payload.get("tool_name", ""), payload.get("tool_input") or {})
    session = payload.get("session_id") or ""
    if payload.get("hook_event_name") == "PostToolUse":
        if guard is not None and guard.decision == "ask" and session:
            remember(session, guard)
        return 0
    output = {}
    if decision := decide(guard, session):
        output["hookSpecificOutput"] = decision
    if warning := stray_warning(session, text):
        output["systemMessage"] = warning
    if output:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
