from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "subpowers"
PROFILE = PLUGIN / "hooks" / "profile.py"
VERSION = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]
REPLY = (PLUGIN / "hooks" / "reply.md").read_text().strip()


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


def piloted(repo: Path, version: str | None = None) -> None:
    (repo / "docs" / "subpowers").mkdir(parents=True)
    plugin = f"plugin: {version}\n" if version else ""
    (repo / "docs" / "subpowers" / "profile.md").write_text(f"pilot: someone\n{plugin}")


def context(repo: Path) -> str:
    return json.loads(prompt(repo).stdout)["hookSpecificOutput"]["additionalContext"]


def test_missing_profile_asks_for_the_pilot(tmp_path: Path) -> None:
    subpowered(tmp_path)

    asked = context(tmp_path)

    assert "docs/subpowers/profile.md" in asked
    assert "name, handle or email" in asked
    assert ".gitignore" in asked
    assert "unknown (unattended)" in asked
    assert f"plugin: {VERSION}" in asked
    assert "`plugin:`" not in asked
    assert "settings.md" not in asked
    assert "design" not in asked


def test_older_recorded_version_reasks_with_current_answers(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, "0.1.0")

    asked = context(tmp_path)

    assert "someone" in asked
    assert "keep" in asked
    assert f"plugin: {VERSION}" in asked


def test_profile_without_version_reasks(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path)

    assert "someone" in context(tmp_path)


def test_current_version_adds_only_the_reply_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, VERSION)

    assert context(tmp_path) == REPLY


def test_newer_recorded_version_adds_only_the_reply_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, "999.0.0")

    assert context(tmp_path) == REPLY


def test_repo_without_subpowers_adds_only_the_reply_shape(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    assert context(tmp_path) == REPLY


def test_outside_a_repo_adds_only_the_reply_shape(tmp_path: Path) -> None:
    assert context(tmp_path) == REPLY


def test_reply_shape_makes_the_next_step_runnable() -> None:
    assert "### Reply shape" in REPLY
    assert "single-line `bash` block" in REPLY
