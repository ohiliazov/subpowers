import json
import os
import shutil
import subprocess
import sys
import time

import autopilot
import pytest
import state
from conftest import ROOT, git, in_process

SCRIPT = ROOT / "scripts" / "autopilot.py"


class Pilot:
    def __init__(self, repo):
        self.repo = repo
        self.folder = repo / ".autopilot"

    def __call__(self, *args, text=None, ok=True, cwd=None):
        code, said = in_process(autopilot.main, list(args), text=text or "", cwd=cwd or self.repo)
        assert (code == 0) == ok, said
        return said

    def draft(self, contract):
        return self("draft", text=json.dumps(contract)).split("approve ")[1].split()[0]

    def start(self, contract, session="s1"):
        self.approve(self.draft(contract), session)
        self("baseline")

    def approve(self, digest, session="s1", ok=True):
        """The owner says yes: the hook showed them this contract, and its command runs."""
        state.show(session, self.repo, digest)
        return self("approve", digest, "--session", session, ok=ok)

    @property
    def run(self):
        return state.read(self.folder / "run.json")

    def age(self, seconds):
        state.beat(self.folder, time.time() - seconds)

    def do(self, title, name=None, text="x\n"):
        """Add an item, commit a file for it and check it."""
        self("add", title)
        self("next")
        item = self.run["items"][-1]
        path = state.Path(item["worktree"])
        (path / (name or f"{item['id']}.txt")).write_text(text)
        git(path, "add", ".")
        git(path, "commit", "-qm", title)
        self("check", item["id"])
        return item["id"]


@pytest.fixture
def pilot(repo):
    return Pilot(repo)


@pytest.fixture
def started(pilot, draft):
    pilot.start(draft)
    return pilot


def test_the_first_draft_sets_the_project_up(pilot, draft):
    """There is no setup command: the state folder is made on first use, and git ignores it."""
    pilot.draft(draft)
    pilot.draft(draft)
    assert (pilot.folder / "contract.json").exists()
    assert git(pilot.repo, "status", "--porcelain", "-uall") == ""


def test_a_draft_shows_the_contract_and_starts_nothing(pilot, draft):
    text = pilot("draft", text=json.dumps(draft))
    assert "The todo list is done" in text
    assert pilot.run is None
    assert "no run" in pilot("next", ok=False).lower()


def test_a_bad_draft_is_refused(pilot, draft):
    assert "job" in pilot("draft", text=json.dumps({**draft, "job": "party"}), ok=False)
    assert "JSON" in pilot("draft", text="{half", ok=False)


def test_approval_is_for_the_contract_that_was_shown(pilot, draft):
    old = pilot.draft(draft)
    pilot.draft({**draft, "goal": "Something else"})
    pilot.approve(old, ok=False)
    pilot.approve(old[:3], ok=False)
    assert pilot.run is None


def test_an_item_goes_from_the_list_to_the_default_branch(started):
    item = started.do("Write the page")
    text = started("ship", item, "--evidence", "The page opens")
    assert "main moved" in text
    assert (started.repo / "1.txt").exists()
    kept = started.run["items"][0]
    assert kept["status"] == "shipped" and kept["evidence"] == "The page opens"
    assert kept["commit"] == git(started.repo, "rev-parse", "main")
    assert git(started.repo, "worktree", "list").count("\n") == 0


def test_shipping_needs_checks_and_evidence(started):
    started("add", "Write")
    started("next")
    path = state.Path(started.run["items"][0]["worktree"])
    (path / "a.txt").write_text("a")
    git(path, "add", ".")
    git(path, "commit", "-qm", "A")
    assert "check" in started("ship", "1", "--evidence", "done", ok=False)
    started("check", "1")
    assert "evidence" in started("ship", "1", "--evidence", " ", ok=False).lower()
    started("ship", "1", "--evidence", "done")


def test_a_failed_check_is_an_error_and_does_not_count(pilot, draft):
    pilot.start({**draft, "checks": ["! test -f bad.txt"]})
    pilot("add", "Break it")
    pilot("next")
    path = state.Path(pilot.run["items"][0]["worktree"])
    (path / "bad.txt").write_text("a")
    git(path, "add", ".")
    git(path, "commit", "-qm", "Bad")
    assert "exited 1" in pilot("check", "1", ok=False)
    pilot("ship", "1", "--evidence", "done", ok=False)


def test_commands_work_from_inside_a_worktree(started):
    started("add", "Write")
    started("next")
    path = started.run["items"][0]["worktree"]
    assert "Write" in started("status", cwd=path)


def test_a_failing_start_becomes_the_first_item(pilot, draft):
    pilot.approve(pilot.draft({**draft, "checks": ["test -f fixed.txt"]}))
    pilot("add", "Later")
    pilot("baseline")
    assert [item["title"] for item in pilot.run["items"]] == ["Make the checks pass", "Later"]
    assert "Make the checks pass" in pilot("next")


def test_a_goal_that_is_already_met_stops_at_once(pilot, draft):
    pilot.start({**draft, "stop": {"goal_check": "test -f app.txt"}})
    assert "goal is met" in pilot("next", ok=False)


def test_reaching_the_goal_stops_the_run(pilot, draft):
    pilot.start({**draft, "stop": {"goal_check": "test -f 1.txt"}})
    assert "Continue" in pilot("decide")
    pilot("ship", pilot.do("Write"), "--evidence", "ok")
    assert "goal is met" in pilot("decide")


def test_blocked_work_is_kept_and_goes_on_the_owner_list(started):
    item = started.do("Publish")
    started("block", item, "--needs", "Your key for the shop")
    kept = started.run["items"][0]
    assert kept["status"] == "blocked"
    assert "on-autopilot/" in kept["note"]
    assert "Your key for the shop" in (started.folder / "for-you.md").read_text()


def test_the_same_work_is_not_added_twice(started):
    started("add", "Write", "--ref", "SHOP-1")
    assert "SHOP-1" in started("add", "Other words", "--ref", "SHOP-1", ok=False)
    started("add", "write ", ok=False)


def test_only_one_item_is_open(started):
    started("add", "One")
    started("add", "Two")
    started("next")
    assert "One" in started("next")
    assert [item["status"] for item in started.run["items"]] == ["doing", "todo"]
    started("fail", "2", "--reason", "x", ok=False)
    started("fail", "9", "--reason", "x", ok=False)


def test_decisions_are_logged(started):
    started("log", "Chose the small font: it fits phones")
    assert "small font" in (started.folder / "decisions.md").read_text()


def test_a_live_run_refuses_a_second(started, draft):
    assert "running" in started("draft", text=json.dumps(draft), ok=False)
    assert "running" in started("resume", "--session", "s2", ok=False)


def test_starts_at_the_same_moment_give_one_run(pilot, draft):
    digest = pilot.draft(draft)
    for name in ("s1", "s2", "s3"):
        state.show(name, pilot.repo, digest)
    command = [sys.executable, str(SCRIPT), "approve", digest, "--session"]
    both = [
        subprocess.Popen([*command, name], cwd=pilot.repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for name in ("s1", "s2", "s3")
    ]
    assert sorted(process.wait() for process in both) == [0, 1, 1]


def test_an_interrupted_run_is_resumed_with_its_work(started):
    started("add", "Write")
    started("next")
    path = state.Path(started.run["items"][0]["worktree"])
    (path / "half.txt").write_text("half")
    started.age(state.STALE + 3600)
    assert "Write" in started("resume", "--session", "s2")
    assert started.run["session"] == "s2"
    assert started.run["paused"] >= state.STALE + 3600
    assert state.project_of("s2") == started.repo
    started("next")
    assert (path / "half.txt").exists()


def test_the_owner_can_stop_and_gets_a_report(started):
    started("ship", started.do("Write"), "--evidence", "Opens on a phone\nand a laptop")
    started("add", "Unfinished")
    started("next")
    (state.Path(started.run["items"][1]["worktree"]) / "half.txt").write_text("half")
    started("log", "Chose blue")
    text = started("stop", "--reason", "Dinner")
    report = next((started.folder / "reports").iterdir()).read_text()
    for part in ("Dinner", "Write", "Opens on a phone and a laptop", "Unfinished", "on-autopilot/", "Chose blue"):
        assert part in report
    assert "reports/" in text
    assert started.run["status"] == "stopped"
    assert git(started.repo, "worktree", "list").count("\n") == 0
    started("next", ok=False)


def test_the_report_says_what_still_waits(started):
    (started.repo / "app.txt").write_text("mine\n")
    started("ship", started.do("Write"), "--evidence", "ok")
    started("stop")
    report = next((started.folder / "reports").iterdir()).read_text()
    assert "git merge --ff-only on-autopilot/main" in report


def test_a_new_run_starts_after_the_old_one_ended(started, draft):
    started("stop")
    started.start(draft, session="s2")
    assert started.run["items"] == [] and started.run["session"] == "s2"


def test_editing_the_contract_ends_the_run(started):
    path = started.folder / "contract.json"
    path.write_text(path.read_text().replace('"allowed": []', '"allowed": ["push"]'))
    started("add", "Write")
    assert "contract changed" in started("next", ok=False)


def test_a_damaged_state_is_named(started):
    (started.folder / "run.json").write_text("{half")
    assert "run.json" in started("status", ok=False)


def test_an_unreachable_source_needs_a_reason(started):
    started("source", "unreachable", ok=False)
    started("source", "unreachable", "--note", "Jira says 401")
    assert "Jira says 401" in started("decide")


def test_an_empty_source_ends_the_run(started):
    started("source", "empty")
    assert "no work left" in started("decide")


def test_outside_a_repository(tmp_path):
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "status"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        env=dict(os.environ),
    )
    assert done.returncode == 1 and "git repository" in done.stderr


def test_nothing_starts_that_the_owner_was_not_shown(pilot, draft):
    digest = pilot.draft(draft)
    assert "owner" in pilot("approve", digest, "--session", "s1", ok=False)
    state.show("s2", pilot.repo, digest)
    pilot("approve", digest, "--session", "s1", ok=False)
    state.show("s1", pilot.repo, "0" * 12)
    pilot("approve", digest, "--session", "s1", ok=False)
    assert pilot.run is None


def test_one_yes_starts_one_run(pilot, draft):
    digest = pilot.draft(draft)
    pilot.approve(digest)
    pilot("stop")
    pilot("approve", digest, "--session", "s1", ok=False)


def test_the_owner_sees_which_branch_work_goes_to(pilot, draft):
    assert "`main`" in pilot("draft", text=json.dumps(draft))
    git(pilot.repo, "branch", "develop")
    pilot.start({**draft, "base": "develop"})
    assert pilot.run["base"] == "develop"
    pilot("stop")
    assert "nowhere" in pilot("draft", text=json.dumps({**draft, "base": "nowhere"}), ok=False)


def test_a_crash_while_shipping_is_picked_up(started, monkeypatch):
    item = started.do("Write")
    save, calls = autopilot.Run.save, []

    def dies_after_landing(run):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        save(run)

    monkeypatch.setattr(autopilot.Run, "save", dies_after_landing)
    with pytest.raises(KeyboardInterrupt):
        started("ship", item, "--evidence", "ok")
    monkeypatch.setattr(autopilot.Run, "save", save)
    assert (started.repo / "1.txt").exists() and started.run["items"][0]["status"] == "doing"
    started("ship", item, "--evidence", "ok")
    assert started.run["items"][0]["status"] == "shipped"


def test_a_failed_ship_is_not_taken_for_a_landed_one(started):
    started("add", "Write")
    started("next")
    started("check", "1")
    for _ in range(2):
        assert "nothing" in started("ship", "1", "--evidence", "ok", ok=False)


def test_the_run_ends_when_a_worktree_is_gone(started):
    started("add", "Write")
    started("next")
    shutil.rmtree(started.run["items"][0]["worktree"])
    started("stop")
    assert started.run["status"] == "stopped"


def test_the_run_ends_when_work_cannot_be_closed_or_landed(started, monkeypatch):
    started("add", "Write")
    started("next")

    def broken(*args, **more):
        raise state.Problem("the disk is full")

    monkeypatch.setattr(autopilot.work, "close_work", broken)
    monkeypatch.setattr(autopilot.work, "land", broken)
    started("stop")
    assert started.run["status"] == "stopped"
    assert "the disk is full" in next((started.folder / "reports").iterdir()).read_text()


def test_the_owner_is_told_when_their_removal_was_followed(started):
    started("ship", started.do("Write"), "--evidence", "ok")
    git(started.repo, "reset", "-q", "--hard", "HEAD~1")
    started("add", "More")
    started("next")
    started("stop")
    assert not (started.repo / "1.txt").exists()
    assert "on-autopilot/removed/" in (started.folder / "for-you.md").read_text()


def test_a_pull_request_has_a_branch_until_the_run_ends(pilot, draft):
    pilot.start({**draft, "allowed": ["pull-request"]})
    text = pilot("ship", pilot.do("Write"), "--evidence", "ok")
    branch = pilot.run["items"][0]["branch"]
    assert branch in text and git(pilot.repo, "rev-parse", branch) == git(pilot.repo, "rev-parse", "main")
    pilot("stop")
    assert git(pilot.repo, "branch", "--list", branch) == ""


def test_checks_that_keep_failing_end_the_attempts(pilot, draft):
    pilot.start({**draft, "checks": ["! test -f bad.txt"]})
    pilot("add", "Write")
    pilot("next")
    path = state.Path(pilot.run["items"][0]["worktree"])
    (path / "bad.txt").write_text("a")
    git(path, "add", ".")
    git(path, "commit", "-qm", "Bad")
    for _ in range(autopilot.TRIES):
        assert "exited 1" in pilot("check", "1", ok=False)
    assert "`fail` it" in pilot("check", "1", ok=False)


def test_a_terminated_check_leaves_nothing_running(pilot, draft):
    pilot.start({**draft, "checks": ["if test -f 1.txt; then echo $$ > $PIDFILE; exec sleep 60; fi"]})
    pilot("add", "Write")
    pilot("next")
    path = state.Path(pilot.run["items"][0]["worktree"])
    (path / "1.txt").write_text("a")
    git(path, "add", ".")
    git(path, "commit", "-qm", "A")
    pidfile = pilot.repo.parent / "pid"
    process = subprocess.Popen(
        [sys.executable, str(SCRIPT), "check", "1"], cwd=pilot.repo, env={**os.environ, "PIDFILE": str(pidfile)}
    )
    end = time.monotonic() + 20
    while not (pidfile.exists() and pidfile.read_text().strip()) and time.monotonic() < end:
        time.sleep(0.05)
    process.terminate()
    assert process.wait(timeout=20) != 0
    with pytest.raises(ProcessLookupError):
        os.kill(int(pidfile.read_text()), 0)
    assert git(pilot.repo, "worktree", "list").count("\n") == 1


def test_an_incomplete_state_is_named(started):
    (started.folder / "run.json").write_text("{}")
    assert "run.json" in started("status", ok=False)


def test_a_released_run_can_be_resumed_at_once(started):
    run = autopilot.Run(started.repo)
    run.release()
    assert "interrupted" in started("status")
    started("resume", "--session", "s2")
    assert started.run["session"] == "s2" and started.run["released"] is None


def test_the_last_step_says_when_the_report_comes(started):
    started("source", "empty")
    said = started("decide")
    assert "End your turn" in said and "report" in said and not (started.folder / "reports").exists()
    assert "report" in started("next", ok=False)


def test_a_crashed_session_frees_its_run_at_once(pilot, draft, claude):
    session = claude()
    pilot.start(draft)
    pilot("add", "Write")
    claude()
    assert "close that session" in pilot("resume", "--session", "s2", ok=False)
    session.crash()
    assert "interrupted" in pilot("status")
    assert "Write" in pilot("resume", "--session", "s2")
    assert pilot.run["session"] == "s2"
    assert "working" in pilot("status")


def test_a_session_that_cannot_be_seen_keeps_its_run_for_a_while(started):
    started.age(600)
    said = started("resume", "--session", "s2", ok=False)
    assert "10 minutes ago" in said and "35 minutes" in said and "claude --resume s1" in said
    started.age(state.STALE + 1)
    started("resume", "--session", "s2")


def test_a_heartbeat_of_an_older_version_still_counts(started):
    (started.folder / "heartbeat").write_text("")
    started("resume", "--session", "s2", ok=False)
