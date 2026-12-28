import json
import os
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
        self("approve", self.draft(contract), "--session", session)
        self("baseline")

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


def test_init_is_private_and_repeatable(pilot):
    pilot("init")
    pilot("init")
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
    pilot("approve", old, "--session", "s1", ok=False)
    pilot("approve", old[:3], "--session", "s1", ok=False)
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
    pilot("approve", pilot.draft({**draft, "checks": ["test -f fixed.txt"]}), "--session", "s1")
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
    assert state.project_of("s2") == started.repo and state.project_of("s1") is None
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
