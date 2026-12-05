#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from common import contract, fingerprint, read_state, repo_root, section, write_state

GREEN = "gate-green"
RED = "gate-red"
TAIL = 40


def gates(root: Path) -> list[str]:
    found = section(contract(root), "Gates")
    if not found:
        return []
    commands = re.findall(r"^\s*[-*]\s+`([^`]+)`", found, re.MULTILINE)
    return [c for c in commands if not re.fullmatch(r"<[^>]*>", c.strip())]


def run(root: Path, command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, shell=True, cwd=root, capture_output=True, text=True, errors="replace")


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    root = repo_root(payload)
    if root is None:
        return 0
    commands = gates(root)
    if not commands:
        return 0
    try:
        tree = fingerprint(root)
    except subprocess.CalledProcessError as exc:
        print(f"subpowers gate: cannot fingerprint the tree, gates not run\n{exc.stderr}", file=sys.stderr)
        return 0 if payload.get("stop_hook_active") else 2
    if tree == read_state(root, GREEN):
        return 0
    if tree == read_state(root, RED):
        print("subpowers gate: still failing on an unchanged tree; stopping without a green gate", file=sys.stderr)
        return 0
    for command in commands:
        result = run(root, command)
        if result.returncode != 0:
            write_state(root, RED, tree)
            output = "\n".join((result.stdout + result.stderr).splitlines()[-TAIL:])
            print(f"subpowers gate failed: `{command}` exited {result.returncode}\n{output}", file=sys.stderr)
            return 2
    write_state(root, GREEN, tree)
    return 0


if __name__ == "__main__":
    sys.exit(main())
