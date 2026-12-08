from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

CONTRACTS = (Path(".claude") / "subpowers.md", Path(".agents") / "subpowers.md")
CHILD_ENV = "SUBPOWERS_REVIEW_CHILD"

_AGY_KEYS = (
    "hookEventName",
    "conversationId",
    "toolCall",
    "workspacePaths",
    "invocationNum",
    "continuationActive",
    "transcriptPath",
)


def is_agy(payload: dict) -> bool:
    return any(key in payload for key in _AGY_KEYS) or bool(
        os.environ.get("PLUGIN_ROOT") and not os.environ.get("CLAUDE_PLUGIN_ROOT")
    )


def is_review_child() -> bool:
    return bool(os.environ.get(CHILD_ENV))


def git(root: Path, *args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, env=env, check=True, capture_output=True, text=True, errors="replace"
    ).stdout.strip()


def repo_root(payload: dict) -> Path | None:
    candidates = [
        os.environ.get("CLAUDE_PROJECT_DIR"),
        payload.get("cwd"),
        *(payload.get("workspacePaths") or []),
    ]
    starts = [c for c in candidates if c] or [os.getcwd()]
    for start in starts:
        try:
            return Path(git(Path(start), "rev-parse", "--show-toplevel"))
        except (subprocess.CalledProcessError, FileNotFoundError, NotADirectoryError):
            continue
    return None


def has_contract(root: Path) -> bool:
    return any((root / rel).is_file() for rel in CONTRACTS)


def contract(root: Path) -> str:
    for rel in CONTRACTS:
        path = root / rel
        if path.is_file():
            return path.read_text()
    return ""


def section(text: str, name: str) -> str | None:
    found = re.search(rf"^## {name}\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return found.group(1) if found else None


def fingerprint(root: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = root / git(root, "rev-parse", "--git-path", "index")
        if real.is_file():
            shutil.copyfile(real, index)
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        git(root, "add", "-A", env=env)
        return git(root, "write-tree", env=env)


def state(root: Path, name: str) -> Path:
    return root / git(root, "rev-parse", "--git-path", "subpowers") / name


def read_state(root: Path, name: str) -> str:
    path = state(root, name)
    return path.read_text().strip() if path.is_file() else ""


def write_state(root: Path, name: str, value: str) -> None:
    path = state(root, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n")
