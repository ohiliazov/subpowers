#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from common import (
    CHILD_ENV,
    contract,
    fingerprint,
    is_agy,
    is_review_child,
    read_state,
    repo_root,
    section,
    write_state,
)

TURN_LIMIT = 40_000
TOOL_LIMIT = 4_000
TIMEOUT = 240
DEFAULT_MODEL = "sonnet"
SEEN = "review-seen"
REPLY = Path(__file__).resolve().parent / "reply.md"
REVIEW_SCHEMA = json.dumps(
    {
        "type": "object",
        "properties": {
            "ok": {"type": "boolean"},
            "violations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "rule": {"type": "string"},
                        "where": {"type": "string"},
                        "why": {"type": "string"},
                    },
                    "required": ["rule", "where", "why"],
                },
            },
        },
        "required": ["ok", "violations"],
    }
)
INSTRUCTIONS = """You are a strict reviewer. Judge ONLY the assistant's last turn below against the rules below.
A violation is something the turn says or writes that a rule forbids, or something a rule requires that the turn
skipped. Check the logic of what was written too: a plan must read as a plan and an actual timeline as what happened,
and every statement must make sense in its own frame. Ignore rules the turn had no occasion to apply. Do not invent
rules. Reply with JSON only, no prose: {"ok": true, "violations": []} or {"ok": false, "violations": [{"rule":
"<the rule, quoted or numbered>", "where": "<message or file>", "why": "<what in the turn breaks it>"}]}."""


def items(root: Path) -> list[str] | None:
    found = section(contract(root), "Review")
    if found is None:
        return None
    return [item.strip() for item in re.findall(r"^\s*[-*]\s+`([^`]+)`", found, re.MULTILINE)]


def settings(entries: list[str]) -> tuple[list[str], str | None]:
    files, model = [], None
    for item in entries:
        if item.startswith("model:"):
            model = item.split(":", 1)[1].strip() or None
        elif not re.fullmatch(r"<[^>]*>", item):
            files.append(item)
    return files, model


def rule_files(root: Path, listed: list[str], agy: bool = False) -> list[Path]:
    home = Path(os.environ.get("HOME", str(Path.home())))
    found = [Path(item).expanduser() if item.startswith("~") else root / item for item in listed]
    names = ("CLAUDE.md", "AGENTS.md", "GEMINI.md") if agy else ("CLAUDE.md",)
    parent = root.parent
    while parent != home and parent != parent.parent:
        for name in names:
            found.append(parent / name)
        parent = parent.parent
    for name in names:
        found.append(home / name)
    found.append(home / ".claude" / "CLAUDE.md")
    found.append(REPLY)
    if agy:
        found += [home / ".gemini" / "GEMINI.md", home / ".gemini" / "config" / "AGENTS.md"]
    unique: dict[Path, Path] = {}
    for path in found:
        if path.is_file():
            unique.setdefault(path.resolve(), path)
    return list(unique.values())


def blocks(entry: dict) -> list:
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return content if isinstance(content, list) else []


def real_user(entry: dict) -> bool:
    if entry.get("type") != "user":
        return False
    return any(isinstance(block, dict) and block.get("type") == "text" for block in blocks(entry))


def render(block: dict) -> str | None:
    if block.get("type") == "text":
        return f"[assistant message]\n{block.get('text', '')}"
    if block.get("type") == "tool_use":
        inputs = json.dumps(block.get("input", {}), ensure_ascii=False)[:TOOL_LIMIT]
        return f"[tool {block.get('name')}]\n{inputs}"
    return None


def render_agy_entry(entry: dict) -> list[str]:
    parts = []
    text = entry.get("response") or entry.get("modified_response") or entry.get("content") or entry.get("text")
    if isinstance(text, str) and text.strip():
        parts.append(f"[assistant message]\n{text}")
    for call in entry.get("tool_calls") or []:
        if isinstance(call, dict):
            inputs = json.dumps(call.get("args", {}), ensure_ascii=False)[:TOOL_LIMIT]
            parts.append(f"[tool {call.get('name')}]\n{inputs}")
    return parts


def last_turn(transcript: Path) -> str:
    entries = []
    for line in transcript.read_text(errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if any(entry.get("type") in ("USER_INPUT", "PLANNER_RESPONSE") for entry in entries):
        start = max((i for i, entry in enumerate(entries) if entry.get("type") == "USER_INPUT"), default=-1)
        parts = [
            rendered
            for entry in entries[start + 1 :]
            if entry.get("type") == "PLANNER_RESPONSE"
            for rendered in render_agy_entry(entry)
        ]
        return "\n\n".join(parts)[-TURN_LIMIT:]
    start = max((i for i, entry in enumerate(entries) if real_user(entry)), default=-1)
    parts = [
        rendered
        for entry in entries[start + 1 :]
        if entry.get("type") == "assistant"
        for block in blocks(entry)
        if isinstance(block, dict) and (rendered := render(block))
    ]
    return "\n\n".join(parts)[-TURN_LIMIT:]


def judge_command(model: str | None, agy: bool = False) -> list[str]:
    override = os.environ.get("SUBPOWERS_REVIEW_JUDGE")
    if override:
        return shlex.split(override)
    use_agy = agy or (shutil.which("claude") is None and shutil.which("agy") is not None)
    if use_agy:
        cmd = [
            "agy",
            "-p",
            "--output-format",
            "json",
            "--disable-slash-commands",
            "--mode",
            "plan",
            "--json-schema",
            REVIEW_SCHEMA,
        ]
        if model:
            cmd += ["--model", model]
        return cmd
    return [
        "claude",
        "-p",
        "--model",
        model or DEFAULT_MODEL,
        "--tools",
        "",
        "--no-session-persistence",
        "--settings",
        json.dumps({"disableAllHooks": True}),
        "--output-format",
        "json",
    ]


def verdict(raw: str) -> dict:
    outer = json.loads(raw)
    inner = outer.get("structured_output") or outer.get("result") or outer.get("response") or outer.get("text") or outer
    if isinstance(inner, str):
        match = re.search(r"\{.*\}", inner, re.DOTALL)
        inner = json.loads(match.group(0)) if match else {}
    return inner if isinstance(inner, dict) else {}


def report(violations: list[dict]) -> str:
    lines = [f"- {v.get('rule', '?')} — {v.get('where', '?')}: {v.get('why', '?')}" for v in violations]
    head = (
        f"subpowers review: {len(violations)} rule violation(s) in this turn; fix them, then reply with the correction "
        "only: the user has already read the earlier answer, so do not send the earlier answer again"
    )
    return "\n".join([head, *lines])


def allow(agy: bool, warning: str | None = None) -> int:
    if warning:
        print(warning, file=sys.stderr)
    if agy:
        print(json.dumps({"decision": "allow"}))
    return 0


def block(agy: bool, message: str) -> int:
    if agy:
        print(json.dumps({"decision": "continue", "reason": message}))
        return 0
    print(message, file=sys.stderr)
    return 2


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    agy = is_agy(payload)
    if is_review_child():
        return allow(agy)
    active = bool(payload.get("continuationActive") if agy else payload.get("stop_hook_active"))
    if active:
        return allow(agy)
    root = repo_root(payload)
    listed_items = items(root) if root else None
    if listed_items is None:
        return allow(agy)
    transcript = Path(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    turn = last_turn(transcript) if transcript.is_file() else ""
    if not turn.strip():
        return allow(agy)
    try:
        tree = fingerprint(root)
    except subprocess.CalledProcessError:
        tree = ""
    seen = f"{tree}:{hashlib.sha256(turn.encode()).hexdigest()}" if tree else ""
    if seen and seen == read_state(root, SEEN):
        return allow(agy)
    listed, model = settings(listed_items)
    rules = "\n\n".join(f"### {path}\n{path.read_text(errors='replace')}" for path in rule_files(root, listed, agy=agy))
    prompt = f"{INSTRUCTIONS}\n\n## Rules\n\n{rules}\n\n## The assistant's last turn\n\n{turn}\n"
    try:
        result = subprocess.run(
            judge_command(model, agy=agy),
            check=True,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            cwd=root,
            env={**os.environ, CHILD_ENV: "1"},
        )
        decided = verdict(result.stdout)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError) as exc:
        return allow(agy, f"subpowers review not run: {type(exc).__name__}")
    if seen:
        write_state(root, SEEN, seen)
    violations = [v for v in decided.get("violations") or [] if isinstance(v, dict)]
    if not violations:
        return allow(agy)
    return block(agy, report(violations))


if __name__ == "__main__":
    sys.exit(main())
