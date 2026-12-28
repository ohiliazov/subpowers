import json
import os
import subprocess

import goodbye
import keep_going
import owner
import permissions
import pytest
import state
import welcome_back
from conftest import ROOT, in_process
from test_autopilot import Pilot

MAINS = {
    "goodbye": goodbye,
    "keep_going": keep_going,
    "owner": owner,
    "permissions": permissions,
    "welcome_back": welcome_back,
}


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


def test_talking_is_not_progress(started):
    started("add", "Write")
    for number in range(6):
        started("log", f"Still waiting {number}")
        started("for-you", f"Look at {number}")
        assert "Continue" in stop(started.repo)["reason"]
    assert "No progress" in stop(started.repo)["reason"]


def test_a_background_command_is_waited_for(started):
    started("add", "Write")
    for _ in range(10):
        assert (
            stop(started.repo, background_tasks=[{"type": "shell", "status": "running", "command": "npm test"}]) is None
        )
    for server in ("npm run dev", "npm start", "vite", "tail -f log", "python -m http.server", "docker compose up"):
        assert stop(started.repo, background_tasks=[{"type": "shell", "status": "running", "command": server}]), server
        started("add", server)


def test_recorded_progress_resets_that_count(started):
    for number in range(10):
        started("add", f"Item {number}")
        assert "Continue" in stop(started.repo)["reason"]


def test_a_damaged_state_lets_the_session_end_and_says_so(started):
    (started.folder / "run.json").write_text("{half")
    assert "run.json" in stop(started.repo)["systemMessage"]


# -- the owner's words


@pytest.mark.parametrize("prompt", ["/autopilot:autopilot stop", " /autopilot stop\n", "/autopilot stop: it is late"])
def test_the_owner_stops_the_run_by_command(started, prompt):
    found = hook("owner", {"session_id": "s2", "cwd": str(started.repo), "prompt": prompt})
    assert started.run["status"] == "stopped"
    assert "reports/" in found["hookSpecificOutput"]["additionalContext"]
    assert stop(started.repo) is None


def test_a_goal_that_starts_with_stop_is_not_a_stop(started):
    prompt = "/autopilot:autopilot stop the cart from charging twice"
    found = hook("owner", {"session_id": "s1", "cwd": str(started.repo), "prompt": prompt})
    assert started.run["status"] == "running"
    assert "`/autopilot:autopilot stop`" in found["hookSpecificOutput"]["additionalContext"]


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
        ('AP=/x/autopilot.py; python3 "$AP" approve {} --session s1', {}),
        ('autopilot() {{ python3 "/x/autopilot.py" "$@"; }}\nautopilot approve {} --session s1', {}),
        ("alias ap='python3 /x/autopilot.py'; ap approve {} --session s1", {}),
    ],
)
def test_an_approval_that_is_not_the_owners_is_denied(pilot, draft, command, more):
    assert bash(pilot.repo, command.format(pilot.draft(draft)), **more)


def test_only_the_owner_stops(started):
    assert bash(started.repo, "python3 /x/autopilot.py stop --reason done")
    assert bash(started.repo, 'AP=/x/autopilot.py; python3 "$AP" stop')
    assert not bash(started.repo, "python3 /x/autopilot.py log 'Told the worker to stop and approve nothing'")


def test_an_answer_counts_only_for_the_call_it_was_given_to(pilot, draft):
    digest = pilot.draft(draft)
    command = f"python3 /x/autopilot.py approve {digest} --session s1"
    assert ask(pilot.repo, "Bash", {"command": command})["permissionDecision"] == "ask"
    assert ask(pilot.repo, "Bash", {"command": "ls"}) is None
    pilot("approve", digest, "--session", "s1", ok=False)
    ask(pilot.repo, "Bash", {"command": command})
    pilot("approve", digest, "--session", "s1")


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
    *("rm -rf .autopilot", "echo x > app.txt", "sed -i '' s/one/two/ app.txt", "git add -A"),
    *("# it's ready\ngit push origin main", "cat > /tmp/a.md <<'EOF'\nDon't\nEOF\ngit push origin main"),
    *("bash -lc 'git push'", "if git push origin main; then echo ok; fi", "{ git push; }"),
    *("sudo -u me git push", "env -u X git push", "git fetch origin main:main"),
    *("./deploy.sh", "bash scripts/deploy.sh", "npm run deploy:prod", "rsync -av dist/ pi:/srv/app"),
    *("aws s3 sync dist s3://b", "gcloud run deploy x", "cdk deploy", "npx vercel --prod", "npx wrangler deploy"),
    *("python -m twine upload dist/*", "uv run twine upload dist/*", "docker buildx build --push -t x ."),
    *("docker compose -f a.yml push", "docker --context pi compose up -d", "kubectl --context prod -n web apply -f x"),
    *("curl -sX POST https://example.com", "curl -sXPOST https://example.com", "curl -sd '{}' https://example.com"),
    *("wget --post-data=a=b https://example.com", "curl -d http://localhost https://example.com"),
    *("gh -R a/b pr merge 3", "gh api graphql -f query='mutation { x }'", "jira issue delete A-1"),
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
    *("python3 /x/autopilot.py for-you 'Run `git push origin main` yourself'", "git commit -m 'Explain `git push`'"),
    "cat > /tmp/d.md <<'EOF'\nDeploy:\ngit push origin main\nssh pi\nEOF",
    *("gh api -X GET search/issues -f q=x", "gh api graphql -f query='{ viewer { login } }'", "gh pr checkout 3"),
    *("gh run download 3", "gh -R a/b pr view 3", "wget -T 10 https://example.com", "git stash list"),
    *("git remote update", "acli jira workitem comment list --key A-1", "aws s3 ls", "vercel dev", "npx wrangler dev"),
    *("cat scripts/deploy.sh", "python tests/test_deploy.py", "npm test -- deploy.test.ts", "rsync -a a/ b/"),
    *("curl -G -d a=b https://example.com", "curl -s -o out -H 'A: b' https://example.com"),
    *("kubectl rollout status deploy/x", "docker compose up -d", "git fetch origin", "npm run build 2>&1 | tail -3"),
]


@pytest.mark.parametrize("command", OUTWARD)
def test_what_leaves_the_computer_is_denied(started, command):
    assert bash(started.repo, command)
    assert bash(started.repo, command, agent_id="a1")


@pytest.mark.parametrize("command", LOCAL)
def test_local_work_is_not_in_the_way(started, command):
    started("add", "Write")
    started("next")
    assert ask(started.run["items"][0]["worktree"], "Bash", {"command": command}) is None


@pytest.mark.parametrize("command", OUTWARD)
def test_without_a_run_nothing_is_denied(started, command):
    assert ask(started.repo, "Bash", {"command": command}, session="other") is None


def allowing(pilot, draft, *names):
    pilot.start({**draft, "allowed": list(names)})
    return pilot.repo


def test_an_allowed_push_is_only_the_default_branch(pilot, draft):
    repo = allowing(pilot, draft, "push")
    for command in ("git push origin main", "git push origin main 2>&1 | tail -3", "git push origin main > /tmp/log"):
        assert not bash(repo, command), command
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


MORE_READS = (
    "mcp__plugin_playwright_playwright__browser_navigate",
    "mcp__jira__get_comment",
    "mcp__jira__jira_get_issue",
    "mcp__gitlab__get_merge_request",
    "mcp__github__get_workflow_run",
    "mcp__context7__resolve-library-id",
)


def test_connector_tools(started):
    for tool in ("mcp__jira__getJiraIssue", "mcp__x__search_issues", "mcp__Claude_Browser__computer", *MORE_READS):
        assert not denied(started.repo, tool, {}), tool
    for tool in (
        "mcp__slack__send_message",
        "mcp__jira__transitionJiraIssue",
        "mcp__jira__addCommentToJiraIssue",
        "mcp__x__get_and_delete",
        "mcp__x__status_update",
        "mcp__x__run_query",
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


def test_the_owners_lists_change_only_when_something_ships(started):
    for name in ("backlog.md", "active.md", "plans/later.md"):
        found = ask(started.repo, "Edit", {"file_path": str(started.repo / ".subpowers" / name)})
        assert found["permissionDecision"] == "deny" and "for-you" in found["permissionDecisionReason"]
    assert bash(started.repo, "rm .subpowers/active.md")
    assert not bash(started.repo, "cat .subpowers/backlog.md")


def test_the_owner_checkout_is_not_committed_to(started):
    started("add", "Write")
    started("next")
    path = started.run["items"][0]["worktree"]
    for command in ("git commit -am x", "git stash", f"cd {path} && git -C {started.repo} rebase main"):
        assert bash(started.repo, command), command
    for command in (f"rm -rf {path}", f"git worktree remove --force {path}", "cd .. && rm -rf shop/.autopilot"):
        assert bash(started.repo, command), command
    for command in (
        f"cd {path} && git commit -am x",
        f"cd {path} && rm app.txt && echo x > b.txt",
        f"git -C {path} merge main",
        "git log",
    ):
        assert not bash(started.repo, command), command


def test_a_damaged_state_still_denies_what_leaves(started):
    (started.folder / "run.json").write_text("{half")
    assert bash(started.repo, "git push origin main")
    assert not bash(started.repo, "git log")


@pytest.mark.parametrize("text", ["{}", '{"status": "running"}'])
def test_an_incomplete_state_still_denies_what_leaves(started, text):
    (started.folder / "run.json").write_text(text)
    assert bash(started.repo, "git push origin main")


def test_a_crash_of_the_check_lets_nothing_through(started, monkeypatch):
    def broken(*args):
        raise KeyError("surprise")

    monkeypatch.setattr(permissions, "run_problem", broken)
    assert bash(started.repo, "ls")
    assert ask(started.repo, "Bash", {"command": "ls"}, session="other") is None


# -- agents that outlive their run


def test_an_agent_stays_bound_after_the_owner_stops_the_run(pilot, draft):
    repo = allowing(pilot, draft, "push")
    assert not bash(repo, "git push origin main", agent_id="a1")
    hook("owner", {"session_id": "s1", "cwd": str(repo), "prompt": "/autopilot:autopilot stop"})
    assert bash(repo, "git push origin main", agent_id="a1")
    assert bash(repo, "git commit -am x", agent_id="a1")
    assert not bash(repo, "ls", agent_id="a1")
    assert ask(repo, "Bash", {"command": "git push origin main"}) is None
    assert ask(repo, "Bash", {"command": "git push origin main"}, agent_id="later") is None


def test_working_agents_keep_the_run_alive(started):
    started.age(state.STALE + 60)
    bash(started.repo, "ls", agent_id="a1")
    started("resume", "--session", "s2", ok=False)


def test_a_session_that_lost_the_run_may_do_nothing_outside(pilot, draft):
    repo = allowing(pilot, draft, "push")
    pilot.age(state.STALE + 60)
    pilot("resume", "--session", "s2")
    assert bash(repo, "git push origin main")
    assert bash(repo, "python3 /x/autopilot.py ship 1 --evidence x")
    assert not bash(repo, "python3 /x/autopilot.py status")
    assert not bash(repo, "git push origin main", session="s2")
    assert stop(repo) is None
    assert ask(repo, "Bash", {"command": "git push origin main"}) is None


# -- coming back


def test_a_session_that_ends_frees_its_run(started):
    hook("goodbye", {"session_id": "other", "cwd": str(started.repo)})
    started("resume", "--session", "s2", ok=False)
    hook("goodbye", {"session_id": "s1", "cwd": str(started.repo), "reason": "clear"})
    found = hook("welcome_back", {"session_id": "s2", "cwd": str(started.repo), "source": "clear"})
    assert "interrupted" in found["hookSpecificOutput"]["additionalContext"]
    started("resume", "--session", "s2")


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
    assert len(commands) == 5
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


def test_the_approval_fits_where_claude_code_shows_it(pilot, draft):
    """The prompt shows ten lines and folds the rest, and the owner has to see all they agree to."""
    stops = {"goal_check": "make goal", "max_items": 9, "max_hours": 6}
    digest = pilot.draft({**draft, "allowed": ["push", "pull-request", "jira-update"], "stop": stops})
    found = ask(pilot.repo, "Bash", {"command": f"python3 /x/autopilot.py approve {digest} --session s1"})
    shown = found["permissionDecisionReason"]
    assert len(shown.splitlines()) <= 8
    for part in ("make goal", "9 items", "6 hours", "no work is left", "in a row", "waits for you", "Jira", "`main`"):
        assert part in shown


def test_reopening_a_crashed_session_takes_its_run_back(pilot, draft, claude):
    """The time it was closed is no working time, and nobody else can take the run any more."""
    session = claude()
    pilot.start(draft)
    pilot.age(1200)
    session.crash()
    claude()
    found = hook("welcome_back", {"session_id": "s1", "cwd": str(pilot.repo), "source": "resume"})
    assert "This session holds" in json.dumps(found)
    assert 1200 <= pilot.run["paused"] < 1260
    pilot("resume", "--session", "s2", ok=False)


def test_a_new_session_is_told_about_a_crashed_one(pilot, draft, claude):
    session = claude()
    pilot.start(draft)
    session.crash()
    found = hook("welcome_back", {"session_id": "s2", "cwd": str(pilot.repo), "source": "startup"})
    assert "was interrupted" in json.dumps(found)
