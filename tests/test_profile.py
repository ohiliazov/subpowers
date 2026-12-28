from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "subpowers"
PROFILE = PLUGIN / "hooks" / "profile.py"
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


def profiled(repo: Path, text: str, path: str = ".subpowers/profile.md") -> Path:
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    return target


SETTLED = "reply: plain\nlanguage: English\nquestions: 3\n"


def context(repo: Path) -> str:
    return json.loads(prompt(repo).stdout)["hookSpecificOutput"]["additionalContext"]


def test_a_repo_is_told_where_its_files_are_and_nothing_is_asked(tmp_path: Path) -> None:
    subpowered(tmp_path)

    added = context(tmp_path)

    assert added.startswith("# Subpowers core rules")
    assert added.endswith(f"Subpowers files of this repo: `{tmp_path.resolve()}/.subpowers/`.")
    assert not (tmp_path / ".subpowers").exists()


def test_work_under_way_is_named(tmp_path: Path) -> None:
    subpowered(tmp_path)
    profiled(tmp_path, "# Badges on the profile\n\nStatus: draft\n", ".subpowers/active.md")
    profiled(tmp_path, "- Dark mode\n", ".subpowers/backlog.md")

    added = context(tmp_path)

    assert "`active.md` (Badges on the profile)" in added
    assert "`backlog.md`" in added.rsplit("\n\n", 1)[-1]
    assert "Dark mode" not in added


def test_a_linked_worktree_is_pointed_at_the_main_checkout(tmp_path: Path) -> None:
    repo, linked = tmp_path / "repo", tmp_path / "linked"
    repo.mkdir()
    subpowered(repo)
    author = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run(["git", *author, "commit", "-q", "--allow-empty", "-m", "Start"], cwd=repo, check=True)
    subprocess.run(["git", "worktree", "add", "-q", str(linked)], cwd=repo, check=True)
    profiled(repo, "reply: plain\nlanguage: Ukrainian\nquestions: 2\n")

    added = context(linked)

    assert f"`{repo.resolve()}/.subpowers/`" in added
    assert "Write replies in Ukrainian." in added


def test_an_older_profile_moves_and_keeps_its_settings(tmp_path: Path) -> None:
    subpowered(tmp_path)
    old = profiled(tmp_path, "pilot: someone\n" + SETTLED, "docs/subpowers/profile.md")

    context(tmp_path)

    assert not old.exists()
    assert (tmp_path / ".subpowers" / "profile.md").read_text() == "pilot: someone\n" + SETTLED
    assert (tmp_path / ".subpowers" / ".gitignore").read_text() == "*\n"


def test_an_older_profile_that_git_tracks_is_not_deleted(tmp_path: Path) -> None:
    subpowered(tmp_path)
    old = profiled(tmp_path, SETTLED, "docs/subpowers/profile.md")
    subprocess.run(["git", "add", str(old)], cwd=tmp_path, check=True)

    context(tmp_path)

    assert old.exists()
    assert (tmp_path / ".subpowers" / "profile.md").exists()


def test_repo_without_subpowers_adds_only_the_core(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    assert context(tmp_path).startswith("# Subpowers core rules")


def test_outside_a_repo_adds_only_the_core(tmp_path: Path) -> None:
    assert context(tmp_path).startswith("# Subpowers core rules")


def test_profile_without_settings_keeps_the_earlier_reply_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    path = profiled(tmp_path, "language: English\n")

    added = context(tmp_path)

    assert path.read_text() == "language: English\nreply: adhd\nquestions: 3\n"
    assert ADHD in added
    assert "that reply, language and questions" in added


def test_plain_reply_leaves_out_the_adhd_shape(tmp_path: Path) -> None:
    subpowered(tmp_path)
    profiled(tmp_path, SETTLED)

    added = context(tmp_path)

    assert CORE in added
    assert ADHD not in added
    assert "Write replies in English." in added
    assert "at most 3 per message" in added


def test_settings_render_into_the_core(tmp_path: Path) -> None:
    subpowered(tmp_path)
    profiled(tmp_path, "reply: adhd\nlanguage: Ukrainian\nquestions: 2\n")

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
    profiled(tmp_path, SETTLED)
    (tmp_path / "docs" / "decisions").mkdir(parents=True)
    (tmp_path / "docs" / "decisions" / "README.md").write_text("# Decisions\n")

    added = context(tmp_path)

    assert "This repo's written decisions: `docs/decisions/README.md`." in added
    assert "Step 2" not in added


def test_the_private_decisions_are_pointed_at(tmp_path: Path) -> None:
    subpowered(tmp_path)
    profiled(tmp_path, "# Colours\n", ".subpowers/decisions/colours.md")

    assert f"This repo's written decisions: `{tmp_path.resolve()}/.subpowers/decisions`." in context(tmp_path)
