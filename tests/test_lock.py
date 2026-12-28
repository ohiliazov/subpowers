from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

LOCK = Path(__file__).resolve().parent.parent / "subpowers" / "hooks" / "lock.py"


def user(text: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": text}}


def said(text: str, tool: str = "Write", **inputs: str) -> dict:
    content = [{"type": "text", "text": text}] if text else []
    content.append({"type": "tool_use", "name": tool, "input": inputs})
    return {"type": "assistant", "message": {"role": "assistant", "content": content}}


def write(
    repo: Path, tmp_path: Path, reply: str, target: str = "app.py", tool: str = "Write", content: str = "x"
) -> dict | None:
    log = tmp_path / "t.jsonl"
    path = target if target.startswith("/") else str(repo / target)
    entries = [user("add a badge"), said(reply, tool, file_path=path)]
    log.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
    payload = {
        "cwd": str(repo),
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": path, "content": content},
        "transcript_path": str(log),
    }
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}
    result = subprocess.run(
        [sys.executable, str(LOCK)], check=True, input=json.dumps(payload), capture_output=True, text=True, env=env
    )
    return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout.strip() else None


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    return root


def test_new_idea_turn_cannot_write_to_the_repo(repo: Path, tmp_path: Path) -> None:
    decided = write(repo, tmp_path, "Decision needed: Q1.\n\n`new idea` · badges · round 1")

    assert decided is not None
    assert decided["permissionDecision"] == "deny"
    assert "new idea" in decided["permissionDecisionReason"]


def test_sidetrack_turn_cannot_write_to_the_repo(repo: Path, tmp_path: Path) -> None:
    decided = write(repo, tmp_path, "sidetrack · badges · task 2", tool="Edit")

    assert decided is not None
    assert decided["permissionDecision"] == "deny"


def test_change_turn_writes(repo: Path, tmp_path: Path) -> None:
    assert write(repo, tmp_path, "Adding it.\n\nchange · badges · task 2") is None


def test_unnamed_kind_cannot_write_to_the_repo(repo: Path, tmp_path: Path) -> None:
    decided = write(repo, tmp_path, "")

    assert decided is not None
    assert decided["permissionDecision"] == "deny"
    assert "message kind" in decided["permissionDecisionReason"]


def test_writes_outside_the_repo_pass(repo: Path, tmp_path: Path) -> None:
    assert write(repo, tmp_path, "new idea · badges · round 1", target=str(tmp_path / "scratch" / "tree.md")) is None


@pytest.mark.parametrize("name", ["backlog.md", "active.md", "plans/later.md", "profile.md"])
def test_the_backlog_and_active_work_can_be_written_in_any_kind(repo: Path, tmp_path: Path, name: str) -> None:
    assert write(repo, tmp_path, "new idea · badges · round 1", target=f".subpowers/{name}") is None


def test_the_first_write_keeps_the_folder_out_of_git(repo: Path, tmp_path: Path) -> None:
    write(repo, tmp_path, "change · backlog · added", target=".subpowers/backlog.md")
    (repo / ".subpowers" / "backlog.md").write_text("- Badges\n")

    status = subprocess.run(
        ["git", "status", "--porcelain", "-uall"], cwd=repo, check=True, capture_output=True, text=True
    )
    assert status.stdout == ""


def test_a_gitignore_the_owner_changed_is_left_alone(repo: Path, tmp_path: Path) -> None:
    (repo / ".subpowers").mkdir()
    (repo / ".subpowers" / ".gitignore").write_text("profile.md\n")

    write(repo, tmp_path, "change · backlog · added", target=".subpowers/backlog.md")

    assert (repo / ".subpowers" / ".gitignore").read_text() == "profile.md\n"


def test_a_linked_worktree_uses_the_main_checkout(repo: Path, tmp_path: Path) -> None:
    author = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run(["git", *author, "commit", "-q", "--allow-empty", "-m", "Start"], cwd=repo, check=True)
    linked = tmp_path / "linked"
    subprocess.run(["git", "worktree", "add", "-q", str(linked)], cwd=repo, check=True)

    decided = write(linked, tmp_path, "change · badges · task 1", target=".subpowers/active.md")

    assert decided is not None
    assert decided["permissionDecision"] == "deny"
    assert str((repo / ".subpowers").resolve()) in decided["permissionDecisionReason"]
    main_copy = str(repo.resolve() / ".subpowers" / "active.md")
    assert write(linked, tmp_path, "new idea · badges · round 1", target=main_copy) is None


def test_antigravity_new_idea_turn_is_denied(repo: Path, tmp_path: Path) -> None:
    log = tmp_path / "agy.jsonl"
    entries = [
        {"type": "USER_INPUT", "content": "add a badge"},
        {"type": "PLANNER_RESPONSE", "response": "new idea · x"},
    ]
    log.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
    payload = {
        "cwd": str(repo),
        "hookEventName": "PreToolUse",
        "conversationId": "c1",
        "transcriptPath": str(log),
        "toolCall": {"name": "write_file", "args": {"Path": json.dumps(str(repo / "app.py")), "Content": "x"}},
    }
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT")}

    result = subprocess.run(
        [sys.executable, str(LOCK)], check=True, input=json.dumps(payload), capture_output=True, text=True, env=env
    )

    assert json.loads(result.stdout)["decision"] == "deny"
