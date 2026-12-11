#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from common import contract, fingerprint, is_agy, is_review_child, read_state, repo_root, section, state, write_state

GREEN = "gate-green"
RED = "gate-red"
RUNNING = "gate-running"
TAIL = 40


def gates(root: Path) -> list[str]:
    found = section(contract(root), "Gates")
    if not found:
        return []
    commands = re.findall(r"^\s*[-*]\s+`([^`]+)`", found, re.MULTILINE)
    return [c for c in commands if not re.fullmatch(r"<[^>]*>", c.strip())]


def run(root: Path, command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, shell=True, cwd=root, capture_output=True, text=True, errors="replace")


def running_elsewhere(root: Path) -> bool:
    owner = read_state(root, RUNNING)
    if not owner.isdigit():
        return False
    try:
        os.kill(int(owner), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def run_all(root: Path, commands: list[str], tree: str) -> str | None:
    write_state(root, RUNNING, str(os.getpid()))
    try:
        for command in commands:
            result = run(root, command)
            if result.returncode != 0:
                write_state(root, RED, tree)
                output = "\n".join((result.stdout + result.stderr).splitlines()[-TAIL:])
                return f"subpowers gate failed: `{command}` exited {result.returncode}\n{output}"
        write_state(root, GREEN, tree)
        return None
    finally:
        state(root, RUNNING).unlink(missing_ok=True)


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
    root = repo_root(payload)
    if root is None:
        return allow(agy)
    commands = gates(root)
    if not commands or running_elsewhere(root):
        return allow(agy)
    active = bool(payload.get("continuationActive") if agy else payload.get("stop_hook_active"))
    try:
        tree = fingerprint(root)
    except subprocess.CalledProcessError as exc:
        msg = f"subpowers gate: cannot fingerprint the tree, gates not run\n{exc.stderr}"
        return allow(agy, msg) if active else block(agy, msg)
    if tree == read_state(root, GREEN):
        return allow(agy)
    if tree == read_state(root, RED):
        return allow(agy, "subpowers gate: still failing on an unchanged tree; stopping without a green gate")
    failure = run_all(root, commands, tree)
    return block(agy, failure) if failure else allow(agy)


if __name__ == "__main__":
    sys.exit(main())
