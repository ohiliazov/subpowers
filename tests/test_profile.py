from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "subpowers"
PROFILE = PLUGIN / "hooks" / "profile.py"
VERSION = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]
CORE = "## Message kind"
ADHD = "### Reply shape"


def prompt(repo: Path) -> subprocess.CompletedProcess[str]:
    payload = json.dumps({"cwd": str(repo), "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo), "HOME": str(repo / "home")}
    return subprocess.run(
        [sys.executable, str(PROFILE)], check=True, input=payload, capture_output=True, text=True, env=env
    )


def subpowered(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "subpowers.md").write_text("# Contract\n")


def piloted(repo: Path, version: str | None = None, extra: str = "") -> Path:
    (repo / "docs" / "subpowers").mkdir(parents=True)
    plugin = f"plugin: {version}\n" if version else ""
    path = repo / "docs" / "subpowers" / "profile.md"
    path.write_text(f"pilot: someone\n{plugin}{extra}")
    return path


SETTLED = "reply: plain\nlanguage: English\nquestions: 3\n"


def context(repo: Path) -> str:
    return json.loads(prompt(repo).stdout)["hookSpecificOutput"]["additionalContext"]


def test_missing_profile_asks_for_the_pilot(tmp_path: Path) -> None:
    subpowered(tmp_path)

    asked = context(tmp_path).rsplit("\n\n", 1)[-1]

    assert "docs/subpowers/profile.md" in asked
    assert "name, handle or email" in asked
    assert ".gitignore" in asked
    assert "unknown (unattended)" in asked
    assert f"plugin: {VERSION}" in asked
    assert "reply: plain" in asked
    assert "language: English" in asked
    assert "questions: 3" in asked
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


def test_current_version_adds_only_the_core(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, VERSION, SETTLED)

    added = context(tmp_path)

    assert added.startswith("# Subpowers core rules")
    assert "someone" not in added


def test_newer_recorded_version_adds_only_the_core(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, "999.0.0", SETTLED)

    assert context(tmp_path).startswith("# Subpowers core rules")


def test_repo_without_subpowers_adds_only_the_core(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    assert context(tmp_path).startswith("# Subpowers core rules")


def test_outside_a_repo_adds_only_the_core(tmp_path: Path) -> None:
    assert context(tmp_path).startswith("# Subpowers core rules")


def test_profile_without_settings_keeps_the_earlier_reply_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    path = piloted(tmp_path, VERSION)

    added = context(tmp_path)

    assert path.read_text() == f"pilot: someone\nplugin: {VERSION}\nreply: adhd\nlanguage: English\nquestions: 3\n"
    assert ADHD in added
    assert "reply, language and questions" in added


def test_plain_reply_leaves_out_the_adhd_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, VERSION, SETTLED)

    added = context(tmp_path)

    assert CORE in added
    assert ADHD not in added
    assert "Write replies in English." in added
    assert "at most 3 per message" in added


def test_settings_render_into_the_core(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, VERSION, "reply: adhd\nlanguage: Ukrainian\nquestions: 2\n")

    added = context(tmp_path)

    assert ADHD in added
    assert "single-line `bash` block" in added
    assert "Write replies in Ukrainian." in added
    assert "at most 2 per message" in added


def test_home_profile_applies_outside_subpowers_repos(tmp_path: Path) -> None:
    (tmp_path / "home" / ".config" / "subpowers").mkdir(parents=True)
    (tmp_path / "home" / ".config" / "subpowers" / "profile.md").write_text("reply: adhd\n")

    assert ADHD in context(tmp_path)


def test_decision_folders_are_pointed_at_without_restating_the_rule(tmp_path: Path) -> None:
    subpowered(tmp_path)
    piloted(tmp_path, VERSION, SETTLED)
    (tmp_path / "docs" / "decisions").mkdir()
    (tmp_path / "docs" / "decisions" / "README.md").write_text("# Decisions\n")

    added = context(tmp_path)

    assert "This repo's written decisions: `docs/decisions/README.md`." in added
    assert "Step 2" not in added
