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
    Turn,
    contract,
    fingerprint,
    is_agy,
    is_review_child,
    question_limit,
    read_state,
    read_turn,
    render_core,
    repo_root,
    section,
    write_state,
)

TIMEOUT = 240
DEFAULT_MODEL = "sonnet"
SEEN = "review-seen"
SKILLS = Path(__file__).resolve().parent.parent / "skills"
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
INSTRUCTIONS = """You are a strict reviewer. Judge ONLY the assistant's last turn below against the rules below. The
user's message and the assistant's previous reply are context: they show what was asked and what was already agreed.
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


def rule_files(root: Path, listed: list[str], skills: frozenset[str] = frozenset(), agy: bool = False) -> list[Path]:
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
    found += [SKILLS / name / "SKILL.md" for name in sorted(skills)]
    if agy:
        found += [home / ".gemini" / "GEMINI.md", home / ".gemini" / "config" / "AGENTS.md"]
    unique: dict[Path, Path] = {}
    for path in found:
        if path.is_file():
            unique.setdefault(path.resolve(), path)
    return list(unique.values())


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


def round_problems(said: str, limit: int) -> list[str]:
    asked = re.split(r"(?m)^(?=❓)", said)[1:]
    problems = []
    if len(asked) > limit:
        problems.append(f"{len(asked)} questions in one round; the profile allows {limit}")
    for block in asked:
        if not re.search(r"(?m)^➡️", block):
            label = re.match(r"❓\s*\*\*(Q\d+)\*\*", block)
            problems.append(f"{label.group(1) if label else 'a question'} has no ➡️ recommendation line")
    return problems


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
    transcript = Path(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    current = read_turn(transcript) if transcript.is_file() else Turn()
    if problems := round_problems(current.said, question_limit(root)):
        return block(
            agy, "subpowers review: the question round is malformed; resend it fixed\n- " + "\n- ".join(problems)
        )
    listed_items = items(root) if root else None
    turn = current.turn
    if listed_items is None or not turn.strip():
        return allow(agy)
    try:
        tree = fingerprint(root)
    except subprocess.CalledProcessError:
        tree = ""
    seen = f"{tree}:{hashlib.sha256(turn.encode()).hexdigest()}" if tree else ""
    if seen and seen == read_state(root, SEEN):
        return allow(agy)
    listed, model = settings(listed_items)
    files = rule_files(root, listed, current.skills, agy=agy)
    sections = [f"### subpowers core rules\n{render_core(root)}"]
    sections += [f"### {path}\n{path.read_text(errors='replace')}" for path in files]
    rules = "\n\n".join(sections)
    prompt = (
        f"{INSTRUCTIONS}\n\n## Rules\n\n{rules}\n\n## The user's message\n\n{current.user}\n\n"
        f"## The assistant's previous reply\n\n{current.previous}\n\n## The assistant's last turn\n\n{turn}\n"
    )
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
