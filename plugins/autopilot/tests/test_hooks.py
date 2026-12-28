import json
import os
import subprocess

import keep_going
import owner
import permissions
import pytest
import state
import welcome_back
from conftest import ROOT, in_process
from test_autopilot import Pilot

MAINS = {"keep_going": keep_going, "owner": owner, "permissions": permissions, "welcome_back": welcome_back}


def hook(name, payload):
    code, said = in_process(MAINS[name].main, text=json.dumps(payload))
    assert code == 0, said
    return json.loads(said) if said.strip() else None


@pytest.fixture
def pilot(repo):
    return Pilot(repo)


@pytest.fixture
def started(pilot, draft):
    pilot.start(draft)
    return pilot


def ask(repo, tool, inputs, session="s1", **more):
    payload = {"session_id": session, "cwd": str(repo), "tool_name": tool, "tool_input": inputs, **more}
    found = hook("permissions", payload)
    return found["hookSpecificOutput"] if found else None


def denied(repo, tool, inputs, **more):
    found = ask(repo, tool, inputs, **more)
    return found is not None and found["permissionDecision"] == "deny"


def bash(repo, command, **more):
    return denied(repo, "Bash", {"command": command}, **more)


def stop(repo, session="s1", **more):
    return hook("keep_going", {"session_id": session, "cwd": str(repo), "background_tasks": [], **more})


# -- going on and stopping


def test_a_session_without_a_run_is_left_alone(started):
    assert stop(started.repo, "other") is None
    assert hook("keep_going", {}) is None


def test_saying_done_early_does_not_end_the_run(started):
    started("add", "Write")
    found = stop(started.repo, last_assistant_message="All done!")
    assert found["decision"] == "block" and "Write" in found["reason"]


def test_a_met_condition_ends_the_run_with_a_report(started):
    started("source", "empty")
    found = stop(started.repo)
    assert found["decision"] == "block" and "no work left" in found["reason"] and "reports/" in found["reason"]
    assert started.run["status"] == "stopped"
    assert stop(started.repo) is None
    assert state.project_of("s1") is None


def test_the_session_may_rest_while_its_agent_works(started):
    started("add", "Write")
    assert stop(started.repo, background_tasks=[{"type": "subagent", "status": "running"}]) is None
    assert stop(started.repo, background_tasks=[{"type": "shell", "status": "running", "command": "npm run dev"}])
    check = {"type": "shell", "status": "running", "command": "python3 /x/autopilot.py check 1"}
    assert stop(started.repo, background_tasks=[check]) is None


def test_being_sent_back_without_any_progress_ends_the_run(started):
    started("add", "Write")
    for _ in range(6):
        assert "Continue" in stop(started.repo)["reason"]
    assert "No progress" in stop(started.repo)["reason"]
    assert started.run["status"] == "stopped"


def test_recorded_progress_resets_that_count(started):
    for number in range(10):
        started("add", f"Item {number}")
        assert "Continue" in stop(started.repo)["reason"]


def test_a_damaged_state_lets_the_session_end_and_says_so(started):
    (started.folder / "run.json").write_text("{half")
    assert "run.json" in stop(started.repo)["systemMessage"]


# -- the owner's words


@pytest.mark.parametrize("prompt", ["/autopilot:autopilot stop", "/autopilot stop it is late"])
def test_the_owner_stops_the_run_by_command(started, prompt):
    found = hook("owner", {"session_id": "s2", "cwd": str(started.repo), "prompt": prompt})
    assert started.run["status"] == "stopped"
    assert "reports/" in found["hookSpecificOutput"]["additionalContext"]
    assert stop(started.repo) is None


@pytest.mark.parametrize("prompt", ["stop", "/autopilot:autopilot status", "how does /autopilot stop work?"])
def test_other_words_do_not_stop_it(started, prompt):
    assert hook("owner", {"session_id": "s1", "cwd": str(started.repo), "prompt": prompt}) is None
    assert started.run["status"] == "running"


# -- approval


def test_approving_asks_the_owner_and_shows_the_contract(pilot, draft):
    digest = pilot.draft(draft)
    found = ask(pilot.repo, "Bash", {"command": f'python3 "/x/autopilot.py" approve {digest} --session s1'})
    assert found["permissionDecision"] == "ask"
    assert "The todo list is done" in found["permissionDecisionReason"]


@pytest.mark.parametrize(
    "command, more",
    [
        ("python3 /x/autopilot.py approve 000000000000 --session s1", {}),
        ("python3 /x/autopilot.py approve {} --session other", {}),
        ("python3 /x/autopilot.py approve {} --session s1 && echo x", {}),
        ("python3 /x/autopilot.py approve {} --session s1", {"agent_id": "a1"}),
        ("bash -c 'python3 /x/autopilot.py approve {} --session s1'", {}),
    ],
)
def test_an_approval_that_is_not_the_owners_is_denied(pilot, draft, command, more):
    assert bash(pilot.repo, command.format(pilot.draft(draft)), **more)


def test_only_the_owner_stops(started):
    assert bash(started.repo, "python3 /x/autopilot.py stop --reason done")


# -- what a run may do


OUTWARD = [
    "git push",
    "git push origin main",
    "cd app && git -c a=b push --force",
    "echo hi; git push",
    "bash -c 'git push origin main'",
    'echo "$(git push)"',
    "FOO=1 timeout 5 git push",
    "/usr/bin/git push",
    "git remote set-url origin x",
    "gh pr create --fill",
    "gh pr merge 3",
    "gh issue comment 3 -b hi",
    "gh api repos/a/b/issues -f title=x",
    "gh api -X DELETE repos/a/b",
    "gh workflow run deploy",
    "npm publish",
    "npm run deploy",
    "make deploy-prod",
    "docker push x",
    "kubectl apply -f x",
    "terraform apply",
    "ssh pi ls",
    "scp a b:c",
    "curl -X POST https://example.com",
    "curl -d a=b https://example.com",
    "vercel --prod",
    "jira issue move SHOP-1 Done",
    "git update-ref refs/heads/main HEAD",
    "git branch -f main HEAD",
    "cat > .autopilot/run.json",
]
LOCAL = [
    "git status",
    "git log --oneline",
    "git commit -m 'explain git push'",
    "git diff main -- push.py",
    "gh pr view 3",
    "gh issue list",
    "gh api repos/a/b/issues",
    "npm test",
    "make test",
    "npm run build",
    "docker build .",
    "kubectl get pods",
    "terraform plan",
    "curl https://example.com",
    "curl -X POST http://localhost:8000/login",
    "curl -d a=b http://127.0.0.1:8000",
    "jira issue view SHOP-1",
    "grep -rn 'git push' docs",
    "python3 /x/autopilot.py next",
    "python3 /x/autopilot.py for-you 'Run git push origin main'",
    "echo 'unbalanced",
]


@pytest.mark.parametrize("command", OUTWARD)
def test_what_leaves_the_computer_is_denied(started, command):
    assert bash(started.repo, command)
    assert bash(started.repo, command, agent_id="a1")


@pytest.mark.parametrize("command", LOCAL)
def test_local_work_is_not_in_the_way(started, tmp_path, command):
    assert not bash(tmp_path, command)


@pytest.mark.parametrize("command", OUTWARD)
def test_without_a_run_nothing_is_denied(started, command):
    assert ask(started.repo, "Bash", {"command": command}, session="other") is None


def allowing(pilot, draft, *names):
    pilot.start({**draft, "allowed": list(names)})
    return pilot.repo


def test_an_allowed_push_is_only_the_default_branch(pilot, draft):
    repo = allowing(pilot, draft, "push")
    assert not bash(repo, "git push origin main")
    for command in (
        "git push",
        "git push --force origin main",
        "git push -f origin main",
        "git push origin +main",
        "git push origin :main",
        "git push origin --delete main",
        "git push origin main --tags",
        "git push origin on-autopilot/x",
        "gh pr create",
    ):
        assert bash(repo, command), command


def test_allowed_pull_requests_use_the_run_branches(pilot, draft):
    repo = allowing(pilot, draft, "pull-request")
    for command in ("git push -u origin on-autopilot/2026/1", "gh pr create --fill", "gh pr edit 3 --title x"):
        assert not bash(repo, command), command
    for command in ("git push origin main", "gh pr merge 3", "gh pr close 3", "git push origin on-autopilot/1:main"):
        assert bash(repo, command), command


def test_connector_tools(started):
    for tool in ("mcp__jira__getJiraIssue", "mcp__x__search_issues", "mcp__Claude_Browser__computer"):
        assert not denied(started.repo, tool, {}), tool
    for tool in (
        "mcp__slack__send_message",
        "mcp__jira__transitionJiraIssue",
        "mcp__jira__addCommentToJiraIssue",
        "mcp__x__get_and_delete",
        "mcp__x__frobnicate",
    ):
        assert denied(started.repo, tool, {}), tool


def test_allowed_ticket_updates(pilot, draft):
    repo = allowing(pilot, draft, "jira-update")
    assert not denied(repo, "mcp__jira__transitionJiraIssue", {})
    assert not denied(repo, "mcp__0a1b__addCommentToJiraIssue", {})
    assert not bash(repo, "jira issue move SHOP-1 Done")
    assert denied(repo, "mcp__jira__deleteJiraIssue", {})
    assert denied(repo, "mcp__slack__send_message", {})
    assert denied(repo, "mcp__confluence__updatePage", {})


def test_a_run_asks_nobody(started):
    assert denied(started.repo, "AskUserQuestion", {})
    assert ask(started.repo, "AskUserQuestion", {}, session="other") is None


def test_files_are_changed_only_in_worktrees(started, tmp_path):
    started("add", "Write")
    started("next")
    path = started.run["items"][0]["worktree"]
    assert not denied(started.repo, "Write", {"file_path": f"{path}/a.txt"})
    assert not denied(started.repo, "Write", {"file_path": str(tmp_path / "notes.txt")})
    assert denied(started.repo, "Edit", {"file_path": str(started.repo / "app.txt")})
    assert denied(started.repo, "Write", {"file_path": f"{path}/../../run.json"})
    assert denied(started.repo, "NotebookEdit", {"notebook_path": str(started.repo / "a.ipynb")})


def test_the_owner_checkout_is_not_committed_to(started):
    started("add", "Write")
    started("next")
    path = started.run["items"][0]["worktree"]
    for command in ("git commit -am x", "git stash", f"cd {path} && git -C {started.repo} rebase main"):
        assert bash(started.repo, command), command
    for command in (f"cd {path} && git commit -am x", f"git -C {path} merge main", "git log"):
        assert not bash(started.repo, command), command


def test_a_damaged_state_still_denies_what_leaves(started):
    (started.folder / "run.json").write_text("{half")
    assert bash(started.repo, "git push origin main")
    assert not bash(started.repo, "git log")


# -- coming back


def test_an_interrupted_run_is_offered(started):
    started.age(state.STALE + 60)
    found = hook("welcome_back", {"session_id": "s2", "cwd": str(started.repo), "source": "startup"})
    text = found["hookSpecificOutput"]["additionalContext"]
    assert "interrupted" in text and "The todo list is done" in text


def test_a_live_run_is_named_to_other_sessions(started, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(started.repo))
    payload = {"session_id": "s2", "cwd": "/", "source": "startup"}
    found = hook("welcome_back", payload)
    assert "another session" in found["hookSpecificOutput"]["additionalContext"]


def test_its_own_session_is_told_to_go_on(started):
    started("add", "Write")
    found = hook("welcome_back", {"session_id": "s1", "cwd": str(started.repo), "source": "compact"})
    assert "Write" in found["hookSpecificOutput"]["additionalContext"]


def test_nothing_is_said_without_a_run(repo, tmp_path):
    for folder in (repo, tmp_path):
        assert hook("welcome_back", {"session_id": "s2", "cwd": str(folder), "source": "startup"}) is None


def test_every_hook_runs_as_its_own_process(started):
    manifest = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
    commands = [each["command"] for groups in manifest.values() for group in groups for each in group["hooks"]]
    assert len(commands) == 4
    for command in commands:
        done = subprocess.run(
            command,
            shell=True,
            input=json.dumps({"session_id": "other", "cwd": "/"}),
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT)},
        )
        assert (done.returncode, done.stdout, done.stderr) == (0, "", ""), command
