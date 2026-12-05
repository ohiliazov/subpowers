from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PROFILE = Path(__file__).resolve().parent.parent / "subpowers" / "hooks" / "profile.py"


def prompt(repo: Path) -> subprocess.CompletedProcess[str]:
    payload = json.dumps({"cwd": str(repo), "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}
    return subprocess.run(
        [sys.executable, str(PROFILE)], check=True, input=payload, capture_output=True, text=True, env=env
    )


def subpowered(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "subpowers.md").write_text("# Contract\n")


def test_missing_profile_asks_for_the_pilot_first(tmp_path: Path) -> None:
    subpowered(tmp_path)

    context = json.loads(prompt(tmp_path).stdout)["hookSpecificOutput"]["additionalContext"]

    assert "docs/subpowers/profile.md" in context
    assert "name, handle or email" in context
    assert ".gitignore" in context
    assert "unknown (unattended)" in context


def test_repo_without_subpowers_adds_nothing(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    assert prompt(tmp_path).stdout == ""


def test_existing_profile_adds_nothing(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "docs" / "subpowers").mkdir(parents=True)
    (tmp_path / "docs" / "subpowers" / "profile.md").write_text("pilot: someone\n")

    assert prompt(tmp_path).stdout == ""


def test_outside_a_repo_adds_nothing(tmp_path: Path) -> None:
    assert prompt(tmp_path).stdout == ""
