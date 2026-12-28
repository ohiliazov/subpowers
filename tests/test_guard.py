from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

GUARD = Path(__file__).resolve().parent.parent / "subpowers" / "hooks" / "guard.py"

GUARDS = """- deny `Bash` `git push\\s+(-f|--force)` — Never force-push.
- ask `Bash` `\\bgit push\\b` — Every push to main is a release.
- deny `.*ArtifactComments` `"action": "resolve"` — The owner resolves threads.
- deny `Read` `^(?!.*"limit").*docs/plans/[^/"]+\\.md` — Read the outline first.
- ask `<tool>` `<pattern>` — placeholder"""


def contract(repo: Path, guards: str | None) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".claude").mkdir(exist_ok=True)
    section = f"## Guards\n\n{guards}\n\n" if guards is not None else ""
    (repo / ".claude" / "subpowers.md").write_text(f"# Contract\n\n{section}## Plans\n\n- `dir:` none\n")


def call(repo: Path, tool: str, **inputs: object) -> dict | None:
    payload = json.dumps({"cwd": str(repo), "tool_name": tool, "tool_input": inputs})
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}
    result = subprocess.run(
        [sys.executable, str(GUARD)], check=True, input=payload, capture_output=True, text=True, env=env
    )
    return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout.strip() else None


def test_deny_names_the_rule(tmp_path: Path) -> None:
    contract(tmp_path, GUARDS)
    decision = call(tmp_path, "Bash", command="git push --force origin main")
    assert decision == {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "subpowers guard: Never force-push.",
    }


def test_first_matching_guard_wins_and_ask_prompts(tmp_path: Path) -> None:
    contract(tmp_path, GUARDS)
    assert call(tmp_path, "Bash", command="git push origin main")["permissionDecision"] == "ask"


def test_tool_name_is_a_full_match_regex(tmp_path: Path) -> None:
    contract(tmp_path, GUARDS)
    assert call(tmp_path, "mcp__x__ArtifactComments", action="resolve")["permissionDecision"] == "deny"
    assert call(tmp_path, "BashOutput", command="git push --force") is None


def test_pattern_sees_the_whole_input(tmp_path: Path) -> None:
    contract(tmp_path, GUARDS)
    assert call(tmp_path, "Read", file_path="/r/docs/plans/a.md")["permissionDecision"] == "deny"
    assert call(tmp_path, "Read", file_path="/r/docs/plans/a.md", offset=1, limit=40) is None


def test_no_match_and_placeholders_allow(tmp_path: Path) -> None:
    contract(tmp_path, GUARDS)
    assert call(tmp_path, "Bash", command="git status") is None


def plain_contract(repo: Path, body: str) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".claude").mkdir(exist_ok=True)
    (repo / ".claude" / "subpowers.md").write_text(f"# Contract\n\n{body}")


def test_defaults_apply_without_a_guards_section(tmp_path: Path) -> None:
    plain_contract(tmp_path, "## Plans\n\n- `dir:` none\n")
    assert call(tmp_path, "Bash", command="git push origin main --force")["permissionDecision"] == "deny"
    assert call(tmp_path, "Bash", command="git reset --hard HEAD~1")["permissionDecision"] == "deny"
    assert call(tmp_path, "Bash", command="git clean -fdx")["permissionDecision"] == "deny"
    assert call(tmp_path, "Bash", command="uv add httpx")["permissionDecision"] == "ask"
    assert call(tmp_path, "Bash", command="npm install -D vitest")["permissionDecision"] == "ask"
    assert call(tmp_path, "Bash", command="npm ci && npm install") is None


def test_contract_allow_overrides_a_default(tmp_path: Path) -> None:
    plain_contract(tmp_path, "## Guards\n\n- allow `Bash` `uv add` — Dependencies are free here.\n")
    assert call(tmp_path, "Bash", command="uv add httpx") is None


def test_archive_guard_uses_the_fixed_layout(tmp_path: Path) -> None:
    plain_contract(tmp_path, "## Commands\n")
    assert call(tmp_path, "Grep", pattern="x", path="docs/subpowers/plans/archive")["permissionDecision"] == "ask"
    assert call(tmp_path, "Read", file_path=f"{tmp_path}/docs/subpowers/plans/a.md") is None


def test_plans_opt_out_turns_the_archive_guard_off(tmp_path: Path) -> None:
    for spelling in ("- `dir:` none", "- `dir: none`", "- `dir:` `none`"):
        plain_contract(tmp_path, f"## Plans\n\n{spelling}\n")
        assert call(tmp_path, "Grep", pattern="x", path="docs/subpowers/plans/archive") is None, spelling


def test_the_shipped_template_keeps_the_archive_guard(tmp_path: Path) -> None:
    template = (GUARD.parent.parent / "templates" / "subpowers.md").read_text()
    plain_contract(tmp_path, template.split("\n", 1)[1])
    assert call(tmp_path, "Grep", pattern="x", path="docs/subpowers/plans/archive")["permissionDecision"] == "ask"


def test_no_contract_still_gets_defaults(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    assert call(tmp_path, "Bash", command="git push -f")["permissionDecision"] == "deny"


def hook(repo: Path, state: Path, event: str, session: str, tool: str, **inputs: object) -> dict | None:
    payload = json.dumps(
        {"cwd": str(repo), "hook_event_name": event, "session_id": session, "tool_name": tool, "tool_input": inputs}
    )
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo), "SUBPOWERS_STATE_DIR": str(state)}
    result = subprocess.run(
        [sys.executable, str(GUARD)], check=True, input=payload, capture_output=True, text=True, env=env
    )
    return json.loads(result.stdout)["hookSpecificOutput"] if result.stdout.strip() else None


def test_an_approved_ask_guard_allows_for_the_rest_of_its_session(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    contract(repo, GUARDS)

    assert hook(repo, state, "PreToolUse", "s1", "Bash", command="git push origin main")["permissionDecision"] == "ask"
    hook(repo, state, "PostToolUse", "s1", "Bash", command="git push origin main")

    again = hook(repo, state, "PreToolUse", "s1", "Bash", command="git push origin feature")
    assert again["permissionDecision"] == "allow"
    assert "approved earlier this session" in again["permissionDecisionReason"]
    assert hook(repo, state, "PreToolUse", "s2", "Bash", command="git push origin main")["permissionDecision"] == "ask"
    assert hook(repo, state, "PreToolUse", "s1", "Bash", command="git push -f")["permissionDecision"] == "deny"


def test_archiving_a_plan_or_excluding_the_archive_needs_no_prompt(tmp_path: Path) -> None:
    plain_contract(tmp_path, "")
    assert (
        call(tmp_path, "Bash", command="git mv docs/subpowers/plans/a.md docs/subpowers/plans/archive/2026-a.md")
        is None
    )
    assert call(tmp_path, "Bash", command="git grep -n plan -- ':!docs/subpowers/plans/archive'") is None
    assert call(tmp_path, "Bash", command="cat docs/subpowers/plans/archive/2026-a.md")["permissionDecision"] == "ask"
    assert call(tmp_path, "Bash", command="grep -rn x docs/subpowers/plans/archive")["permissionDecision"] == "ask"


def test_reading_a_secrets_file_asks_and_its_example_does_not(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    assert call(tmp_path, "Read", file_path=f"{tmp_path}/.env")["permissionDecision"] == "ask"
    assert call(tmp_path, "Read", file_path=f"{tmp_path}/backend/.env.prod")["permissionDecision"] == "ask"
    assert call(tmp_path, "Bash", command="cat .env")["permissionDecision"] == "ask"
    assert call(tmp_path, "Bash", command="grep API_KEY backend/.env.prod")["permissionDecision"] == "ask"
    assert call(tmp_path, "Read", file_path=f"{tmp_path}/.env.example") is None
    assert call(tmp_path, "Bash", command="cat .env.example") is None
    assert call(tmp_path, "Bash", command="set -a && . ./.env && ./run.sh") is None


def raw(repo: Path, state: Path, session: str, tool: str, **inputs: object) -> dict | None:
    payload = json.dumps(
        {
            "cwd": str(repo),
            "hook_event_name": "PreToolUse",
            "session_id": session,
            "tool_name": tool,
            "tool_input": inputs,
        }
    )
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo), "SUBPOWERS_STATE_DIR": str(state)}
    result = subprocess.run(
        [sys.executable, str(GUARD)], check=True, input=payload, capture_output=True, text=True, env=env
    )
    return json.loads(result.stdout) if result.stdout.strip() else None


def test_a_bullet_that_is_not_a_guard_is_reported_once_per_session(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    contract(repo, f"{GUARDS}\n- The owner resolves feedback threads.")

    first = raw(repo, state, "s1", "Bash", command="git status")
    assert "The owner resolves feedback threads." in first["systemMessage"]
    assert "## Project rules" in first["systemMessage"]
    assert "hookSpecificOutput" not in first
    assert raw(repo, state, "s1", "Bash", command="git status") is None
    assert "systemMessage" in raw(repo, state, "s2", "Bash", command="git push -f")
    assert raw(repo, state, "s2", "Bash", command="git push -f") == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "subpowers guard: Never force-push.",
        }
    }


def test_a_contract_of_only_guards_reports_nothing(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    contract(
        repo, GUARDS.replace('- deny `.*ArtifactComments` `"action": "resolve"` — The owner resolves threads.\n', "")
    )
    assert raw(repo, state, "s1", "Bash", command="git status") is None


def test_a_guard_on_a_tool_the_hook_never_sees_is_reported(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    contract(repo, GUARDS)

    message = raw(repo, state, "s1", "Bash", command="git status")["systemMessage"]

    assert "ArtifactComments" in message
    assert "Bash|Read|Grep|Glob" in message


def test_shortcut_added_to_code_asks(tmp_path: Path) -> None:
    contract(tmp_path, None)
    decided = call(tmp_path, "Edit", file_path="/r/app.py", old_string="x = 1", new_string="x = 1  # TODO: real value")
    assert decided["permissionDecision"] == "ask"
    assert call(tmp_path, "Write", file_path="/r/app.ts", content="// @ts-ignore\nrun()")["permissionDecision"] == "ask"


def test_shortcut_word_in_markdown_passes(tmp_path: Path) -> None:
    contract(tmp_path, None)
    assert call(tmp_path, "Edit", file_path="/r/notes.md", old_string="a", new_string="a TODO is a shortcut") is None


def test_removing_a_shortcut_passes(tmp_path: Path) -> None:
    contract(tmp_path, None)
    assert call(tmp_path, "Edit", file_path="/r/app.py", old_string="x = 1  # TODO", new_string="x = 1") is None


def test_contract_allow_overrides_the_shortcut_guard(tmp_path: Path) -> None:
    contract(tmp_path, "- allow `Edit|Write` `noqa` — This repo keeps reviewed noqa markers.")
    assert call(tmp_path, "Edit", file_path="/r/app.py", old_string="a", new_string="import x  # noqa: F401") is None
