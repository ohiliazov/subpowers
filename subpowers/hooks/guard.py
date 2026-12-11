#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

from common import WRITES, contract, is_agy, is_review_child, repo_root, section, written

RULE = re.compile(r"^\s*[-*]\s+(deny|ask|allow)\s+`([^`]+)`\s+`([^`]+)`\s+(?:—|--?)\s+(.+?)\s*$")
PLACEHOLDER = re.compile(r"<[^>]*>")
BULLET = re.compile(r"^\s*[-*]\s+\S")
STRAY_PREVIEW = 60
DEFAULTS = Path(__file__).resolve().parent / "guards.md"
OPT_OUT = re.compile(r"^\s*[-*]\s+`?dir:`?\s*`?none`?\s*$", re.MULTILINE)
ARCHIVE = r"docs/subpowers/plans/archive"
WATCHED = ("Bash", "Read", "Grep", "Glob", "Edit", "Write", "NotebookEdit")
AGY_WATCHED = ("run_command", "read_file", "view_file", "grep_search", "find_by_name", "edit_file", "write_file")
TOOL_ALIASES: dict[str, tuple[str, ...]] = {
    "run_command": ("run_command", "Bash"),
    "read_file": ("read_file", "Read"),
    "view_file": ("view_file", "Read"),
    "grep_search": ("grep_search", "Grep"),
    "find_by_name": ("find_by_name", "Glob"),
    "edit_file": ("edit_file", "Edit"),
    "write_file": ("write_file", "Write"),
}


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


def unreachable(text: str, agy: bool = False) -> list[str]:
    watched = (*WATCHED, *AGY_WATCHED) if agy else WATCHED
    return [
        f"{guard.decision} `{guard.tool}`"
        for guard in parse(section(text, "Guards") or "")
        if not any(re.fullmatch(guard.tool, tool) for tool in watched)
    ]


def subject(tool: str, inputs: dict) -> str:
    if tool not in WRITES:
        return json.dumps(inputs, ensure_ascii=False)
    path, added = written(tool, inputs)
    return json.dumps({"path": path, "added": added}, ensure_ascii=False)


def matching(rules: list[Guard], tool: str, inputs: dict) -> Guard | None:
    flat = subject(tool, inputs)
    names = TOOL_ALIASES.get(tool, (tool,))
    for guard in rules:
        if any(re.fullmatch(guard.tool, name) for name in names) and re.search(guard.pattern, flat):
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


def stray_warning(session: str, text: str, agy: bool = False) -> str | None:
    found, unseen = strays(text), unreachable(text, agy=agy)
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
        watched_desc = "|".join((*WATCHED, *AGY_WATCHED)) if agy else "|".join(WATCHED)
        parts.append(
            f"has guards on tools the hook never sees, so they guard nothing: {'; '.join(unseen)}. The hook runs "
            f"only for {watched_desc}."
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


def extract(payload: dict, agy: bool) -> tuple[str, dict, str, str]:
    if agy:
        call = payload.get("toolCall") or {}
        return (
            call.get("name", ""),
            call.get("args") or {},
            payload.get("conversationId") or "",
            payload.get("hookEventName") or "",
        )
    return (
        payload.get("tool_name", ""),
        payload.get("tool_input") or {},
        payload.get("session_id") or "",
        payload.get("hook_event_name") or "",
    )


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    agy = is_agy(payload)
    event = (payload.get("hookEventName") if agy else payload.get("hook_event_name")) or ""
    if is_review_child():
        if agy:
            print("{}" if event == "PostToolUse" else json.dumps({"decision": "allow"}))
        return 0
    root = repo_root(payload)
    if root is None:
        if agy:
            print("{}" if event == "PostToolUse" else json.dumps({"decision": "allow"}))
        return 0
    text = contract(root)
    tool, inputs, session, _ = extract(payload, agy)
    guard = matching(guards(text), tool, inputs)
    if event == "PostToolUse":
        if guard is not None and guard.decision == "ask" and session:
            remember(session, guard)
        if agy:
            print("{}")
        return 0
    decision = decide(guard, session)
    if agy:
        if decision:
            print(
                json.dumps(
                    {
                        "decision": decision["permissionDecision"],
                        "reason": decision["permissionDecisionReason"],
                    }
                )
            )
        else:
            print(json.dumps({"decision": "allow"}))
        return 0
    output = {}
    if decision:
        output["hookSpecificOutput"] = decision
    if warning := stray_warning(session, text):
        output["systemMessage"] = warning
    if output:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
