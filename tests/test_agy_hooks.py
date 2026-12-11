from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / "subpowers" / "hooks"
GUARD = HOOKS / "guard.py"
GATE = HOOKS / "gate.py"
PROFILE = HOOKS / "profile.py"
REVIEW = HOOKS / "review.py"

sys.path.insert(0, str(HOOKS))
import review as review_mod


def git_init(repo: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)


def write_contract(repo: Path, body: str, folder: str = ".claude") -> None:
    (repo / folder).mkdir(exist_ok=True)
    (repo / folder / "subpowers.md").write_text(f"# Contract\n\n{body}")


def run_hook(script: Path, payload: dict, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = {**os.environ, **(env or {})}
    merged.pop("CLAUDE_PROJECT_DIR", None)
    merged.pop("CLAUDE_PLUGIN_ROOT", None)
    return subprocess.run(
        [sys.executable, str(script)],
        check=False,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=merged,
    )


def test_agy_guard_maps_tools_and_formats_protojson(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    git_init(repo)
    write_contract(repo, "## Guards\n\n- allow `Bash` `uv add` — Free.\n", folder=".agents")
    env = {"SUBPOWERS_STATE_DIR": str(state)}

    deny = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin main"}},
        },
        env,
    )
    assert deny.returncode == 0
    assert json.loads(deny.stdout) == {
        "decision": "deny",
        "reason": "subpowers guard: Never force-push: it rewrites history others may have pulled.",
    }

    unmatched = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}},
        },
        env,
    )
    assert json.loads(unmatched.stdout) == {"decision": "allow"}

    overridden = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "uv add httpx"}},
        },
        env,
    )
    assert json.loads(overridden.stdout) == {"decision": "allow"}

    env_ask = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "view_file", "args": {"AbsolutePath": f"{repo}/.env"}},
        },
        env,
    )
    assert json.loads(env_ask.stdout)["decision"] == "ask"

    env_example = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "read_file", "args": {"Path": f"{repo}/.env.example"}},
        },
        env,
    )
    assert json.loads(env_example.stdout) == {"decision": "allow"}

    install_ask = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "agy plugin install foo"}},
        },
        env,
    )
    assert json.loads(install_ask.stdout)["decision"] == "ask"

    post = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PostToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "agy plugin install foo"}},
        },
        env,
    )
    assert json.loads(post.stdout) == {}

    again = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "run_command", "args": {"CommandLine": "agy plugin install bar"}},
        },
        env,
    )
    assert json.loads(again.stdout)["decision"] == "allow"

    archive_ask = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c1",
            "toolCall": {"name": "grep_search", "args": {"SearchPath": "docs/subpowers/plans/archive", "Query": "x"}},
        },
        env,
    )
    assert json.loads(archive_ask.stdout)["decision"] == "ask"


def test_agy_gate_returns_stop_json_and_resolves_workspace_paths(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    elsewhere = tmp_path / "elsewhere"
    repo.mkdir()
    elsewhere.mkdir()
    git_init(repo)
    (repo / "app.txt").write_text("one\n")
    write_contract(repo, "## Gates\n\n- `echo boom && exit 3`\n## Plans\n\n- `dir:` none\n")

    fail = run_hook(
        GATE,
        {
            "cwd": str(elsewhere),
            "workspacePaths": [str(repo)],
            "hookEventName": "Stop",
            "continuationActive": False,
        },
    )
    assert fail.returncode == 0
    fail_out = json.loads(fail.stdout)
    assert fail_out["decision"] == "continue"
    assert "boom" in fail_out["reason"]

    unchanged = run_hook(
        GATE,
        {
            "cwd": str(repo),
            "hookEventName": "Stop",
            "continuationActive": False,
        },
    )
    assert unchanged.returncode == 0
    assert json.loads(unchanged.stdout) == {"decision": "allow"}


def test_agy_profile_runs_only_on_first_invocation(tmp_path: Path) -> None:
    repo, state = tmp_path / "repo", tmp_path / "state"
    repo.mkdir()
    git_init(repo)
    write_contract(repo, "## Guards\n\n- Not a valid guard bullet.\n")
    env = {"SUBPOWERS_STATE_DIR": str(state)}

    first = run_hook(
        PROFILE,
        {
            "cwd": str(repo),
            "hookEventName": "PreInvocation",
            "conversationId": "c1",
            "invocationNum": 0,
        },
        env,
    )
    assert first.returncode == 0
    data = json.loads(first.stdout)
    injected = data["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "docs/subpowers/profile.md" in injected
    assert "Not a valid guard bullet." in injected
    assert data["terminationBehavior"] == ""

    followup = run_hook(
        PROFILE,
        {
            "cwd": str(repo),
            "hookEventName": "PreInvocation",
            "conversationId": "c1",
            "invocationNum": 1,
        },
        env,
    )
    assert followup.returncode == 0
    assert json.loads(followup.stdout) == {}


def test_agy_review_parses_agy_transcript_and_blocks_via_json(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git_init(repo)
    (repo / "AGENTS.md").write_text("1. Never skip checks.\n")
    write_contract(repo, "## Review\n\n- `AGENTS.md`\n")

    log = tmp_path / "transcript.jsonl"
    entries = [
        {"type": "USER_INPUT", "content": "old request"},
        {"type": "PLANNER_RESPONSE", "response": "old answer"},
        {"type": "USER_INPUT", "content": "new request"},
        {
            "type": "PLANNER_RESPONSE",
            "tool_calls": [{"name": "write_file", "args": {"Path": "a.py"}}],
            "response": "All done.",
        },
    ]
    log.write_text("".join(json.dumps(e) + "\n" for e in entries))

    seen = tmp_path / "seen.txt"
    judge = tmp_path / "judge.py"
    verdict = {"ok": False, "violations": [{"rule": "Never skip checks", "where": "reply", "why": "skipped"}]}
    judge.write_text(
        "import json, sys\n"
        f"open({str(seen)!r}, 'w').write(sys.stdin.read())\n"
        f"print(json.dumps({{'response': json.dumps({verdict!r})}}))\n"
    )

    res = run_hook(
        REVIEW,
        {
            "cwd": str(repo),
            "hookEventName": "Stop",
            "continuationActive": False,
            "transcriptPath": str(log),
        },
        {"SUBPOWERS_REVIEW_JUDGE": f"{sys.executable} {judge}", "HOME": str(repo)},
    )
    assert res.returncode == 0
    out = json.loads(res.stdout)
    assert out["decision"] == "continue"
    assert "Never skip checks" in out["reason"]

    prompt = seen.read_text()
    assert "Never skip checks." in prompt
    assert "All done." in prompt
    assert "write_file" in prompt
    assert "## The user's message\n\nnew request" in prompt
    assert "## The assistant's previous reply\n\nold answer" in prompt
    assert "old answer" not in prompt.split("## The assistant's last turn", 1)[1]
    assert "old request" not in prompt

    cont = run_hook(
        REVIEW,
        {
            "cwd": str(repo),
            "hookEventName": "Stop",
            "continuationActive": True,
            "transcriptPath": str(log),
        },
        {"SUBPOWERS_REVIEW_JUDGE": f"{sys.executable} {judge}", "HOME": str(repo)},
    )
    assert cont.returncode == 0
    assert json.loads(cont.stdout) == {"decision": "allow"}


def test_agy_judge_command_omits_default_model_unless_set(monkeypatch) -> None:
    monkeypatch.delenv("SUBPOWERS_REVIEW_JUDGE", raising=False)
    cmd_default = review_mod.judge_command(None, agy=True)
    assert cmd_default[0] == "agy"
    assert "--model" not in cmd_default
    cmd_explicit = review_mod.judge_command("gemini-2.5-pro", agy=True)
    assert "--model" in cmd_explicit
    assert "gemini-2.5-pro" in cmd_explicit


def test_agy_edit_guard_reads_the_quoted_path_and_added_text(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    git_init(repo)

    res = run_hook(
        GUARD,
        {
            "cwd": str(repo),
            "hookEventName": "PreToolUse",
            "conversationId": "c2",
            "toolCall": {
                "name": "edit_file",
                "args": {"Path": json.dumps(str(repo / "app.py")), "Target": "x = 1", "Replacement": "x = 1  # TODO"},
            },
        },
        {"SUBPOWERS_STATE_DIR": str(tmp_path / "state")},
    )

    assert json.loads(res.stdout)["decision"] == "ask"
