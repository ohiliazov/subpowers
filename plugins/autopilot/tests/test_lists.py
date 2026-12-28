import json

import lists
import pytest
import state
from conftest import git
from test_autopilot import Pilot

BACKLOG = """# Backlog

- Dark mode
  Follows the system setting.

  - also on the login page
- Export to CSV
that was wrapped by hand
* [ ] Search

<!--
- not an entry
-->

```
- nor this
```

## Later

- [x] Already done
- Badges
"""

PLAN = """# Dark mode

Backlog: Dark mode
Status: approved 2026-12-28

## Done when

- The page is dark

## Tasks

- [ ] Colours are variables: `app.css`
  Check: `true`
- [ ] A switch
- [~] Print styles: dropped

## Notes

- Nothing yet
"""


@pytest.fixture
def pilot(repo):
    (repo / ".subpowers").mkdir()
    (repo / ".subpowers" / ".gitignore").write_text("*\n")
    return Pilot(repo)


def put(pilot, name, text):
    path = pilot.repo / ".subpowers" / name
    path.write_text(text)
    return path


def own(draft, kind, **more):
    return {**draft, "source": {"kind": kind}, **more}


def do(pilot, title, ref):
    """Add one entry of the owner's list and bring it as far as passed checks."""
    pilot("add", title, "--ref", ref)
    pilot("next")
    item = pilot.run["items"][-1]
    path = state.Path(item["worktree"])
    (path / f"{item['id']}.txt").write_text(title)
    git(path, "add", ".")
    git(path, "commit", "-qm", title)
    pilot("check", item["id"])
    return item["id"]


def texts(kind, text):
    return [entry.text for entry in lists.waiting(kind, text.splitlines(keepends=True))]


def test_entries_are_the_open_bullets_at_the_margin():
    assert texts("backlog", BACKLOG) == ["Dark mode", "Export to CSV", "Search", "Badges"]
    assert texts("active", PLAN) == ["Colours are variables: `app.css`", "A switch"]


def test_removing_an_entry_takes_its_lines_and_no_others(pilot):
    path = put(pilot, "backlog.md", BACKLOG)
    lists.remove(pilot.repo, "Dark  mode", pilot.folder)
    lists.remove(pilot.repo, "Export to CSV", pilot.folder)
    start, end = BACKLOG.index("- Dark"), BACKLOG.index("* [ ] Search")
    assert path.read_text() == BACKLOG[:start] + BACKLOG[end:]


def test_line_endings_stay_as_they_are(pilot):
    path = pilot.repo / ".subpowers" / "backlog.md"
    path.write_bytes(b"- One\r\n- Two\r\n- Three")
    lists.remove(pilot.repo, "Two", pilot.folder)
    assert path.read_bytes() == b"- One\r\n- Three"


def test_an_unknown_entry_is_refused_and_the_open_ones_are_named(pilot):
    put(pilot, "backlog.md", BACKLOG)
    with pytest.raises(state.Problem, match="Badges"):
        lists.find(pilot.repo, "backlog", "Already done")


@pytest.mark.parametrize(
    "kind, text, said",
    [
        ("backlog", None, "does not exist"),
        ("backlog", "# Backlog\n", "no open work"),
        ("active", PLAN.replace("approved 2026-12-28", "draft"), "not approved"),
        ("active", PLAN.replace("[ ]", "[x]"), "no open work"),
    ],
)
def test_a_run_needs_open_and_approved_work(pilot, draft, kind, text, said):
    if text is not None:
        put(pilot, f"{kind}.md", text)
    assert said in pilot("draft", text=json.dumps(own(draft, kind)), ok=False)


def test_a_shipped_feature_leaves_the_backlog(pilot, draft):
    path = put(pilot, "backlog.md", BACKLOG)
    pilot.start(own(draft, "backlog"))
    pilot("ship", do(pilot, "Add a dark theme", "Dark mode"), "--evidence", "ok")
    assert texts("backlog", path.read_text()) == ["Export to CSV", "Search", "Badges"]
    assert pilot.run["needs"] == []
    assert "already that work" in pilot("add", "Again", "--ref", "Dark mode", ok=False)
    assert git(pilot.repo, "status", "--porcelain", "-uall") == ""


def test_what_did_not_ship_stays_in_the_backlog(pilot, draft):
    path = put(pilot, "backlog.md", BACKLOG)
    pilot.start(own(draft, "backlog"))
    pilot("add", "Search")
    pilot("next")
    pilot("fail", "1", "--reason", "Too vague")
    pilot("add", "Badges")
    pilot("block", "2", "--needs", "Pictures")
    assert "already that work" in pilot("add", "Search again", "--ref", "Search", ok=False)
    pilot("stop")
    assert path.read_text() == BACKLOG


def test_a_split_feature_leaves_once_every_part_shipped(pilot, draft):
    path = put(pilot, "backlog.md", "- Dark mode\n")
    pilot.start(own(draft, "backlog"))
    first = do(pilot, "Colours", "Dark mode")
    pilot("add", "Switch", "--ref", "Dark mode")
    pilot("ship", first, "--evidence", "ok")
    assert path.read_text() == "- Dark mode\n"
    pilot("next")
    tree = state.Path(pilot.run["items"][1]["worktree"])
    (tree / "2.txt").write_text("a")
    git(tree, "add", ".")
    git(tree, "commit", "-qm", "Switch")
    pilot("check", "2")
    pilot("ship", "2", "--evidence", "ok")
    assert path.read_text() == ""


def test_an_entry_the_owner_changed_meanwhile_is_reported(pilot, draft):
    path = put(pilot, "backlog.md", "- Dark mode\n")
    pilot.start(own(draft, "backlog"))
    item = do(pilot, "Colours", "Dark mode")
    path.write_text("- Dark mode, but blue\n")
    pilot("ship", item, "--evidence", "ok")
    assert pilot.run["items"][0]["status"] == "shipped"
    assert path.read_text() == "- Dark mode, but blue\n"
    assert "Dark mode" in pilot.run["needs"][0]


def test_only_entries_of_the_list_become_items(pilot, draft):
    put(pilot, "backlog.md", BACKLOG)
    pilot.start(own(draft, "backlog"))
    assert "no open entry" in pilot("add", "A chat bot", ok=False)


def test_a_plan_is_ticked_and_closed(pilot, draft):
    backlog, plan = put(pilot, "backlog.md", BACKLOG), put(pilot, "active.md", PLAN)
    pilot.start(own(draft, "active"))
    pilot("ship", do(pilot, "Colours", "Colours are variables: `app.css`"), "--evidence", "ok")
    assert plan.read_text() == PLAN.replace("[ ] Colours", "[x] Colours")
    pilot("ship", do(pilot, "Switch", "A switch"), "--evidence", "ok")
    assert not plan.exists()
    assert "Dark mode" not in texts("backlog", backlog.read_text())
    pilot("stop")
    assert "The plan is finished" in pilot("report")
    kept = pilot.folder / "reports" / f"{pilot.run['id']}-plan.md"
    assert "- [x] A switch" in kept.read_text()


def planned(pilot, name="dark-mode.md", text="# Dark mode\n"):
    pilot("next")
    path = state.Path(pilot.run["items"][-1]["worktree"]) / name
    path.write_text(text)
    return path


def test_a_plan_is_kept_out_of_git_and_named_in_the_backlog(pilot, draft):
    backlog = put(pilot, "backlog.md", "- Dark mode\n  Everywhere\n- Search")
    pilot.start(own(draft, "backlog", job="plan"))
    pilot("add", "Plan dark mode", "--ref", "Dark mode")
    planned(pilot)
    said = pilot("plan", "1", "dark-mode.md", "--evidence", "Three small tasks")
    assert ".subpowers/plans/dark-mode.md" in said
    assert (pilot.repo / ".subpowers" / "plans" / "dark-mode.md").read_text() == "# Dark mode\n"
    assert backlog.read_text() == "- Dark mode\n  Everywhere\n  Plan: .subpowers/plans/dark-mode.md\n- Search"
    assert git(pilot.repo, "log", "--oneline", "--all").count("\n") == 0
    assert "already that work" in pilot("add", "Again", "--ref", "Dark mode", ok=False)
    pilot("add", "Search")
    planned(pilot, "search.md")
    pilot("plan", "2", "search.md", "--evidence", "ok")
    assert backlog.read_text().endswith("- Search\n  Plan: .subpowers/plans/search.md\n")
    pilot("stop")
    assert ".subpowers/plans/dark-mode.md" in pilot("report")


def test_a_plan_that_waited_goes_with_its_feature(pilot, draft):
    put(pilot, "backlog.md", "- Dark mode\n  Plan: .subpowers/plans/dark.md\n")
    (pilot.repo / ".subpowers" / "plans").mkdir()
    waiting = put(pilot, "plans/dark.md", "# Dark\n")
    pilot.start(own(draft, "backlog"))
    pilot("ship", do(pilot, "Dark", "Dark mode"), "--evidence", "ok")
    assert not waiting.exists()
    assert (pilot.folder / "reports" / f"{pilot.run['id']}-plans" / "dark.md").read_text() == "# Dark\n"


def test_a_plan_file_must_be_one_from_the_worktree(pilot, draft):
    pilot.start({**draft, "job": "plan"})
    pilot("add", "Plan it")
    path = planned(pilot, text=" \n")
    secret = pilot.repo.parent / "secret.md"
    secret.write_text("secret")
    (path.parent / "link.md").symlink_to(secret)
    for name in ("missing.md", "app.txt", str(secret), "link.md", "dark-mode.md"):
        pilot("plan", "1", name, "--evidence", "ok", ok=False)
    path.write_text("# Plan\n")
    git(path.parent, "add", "dark-mode.md")
    assert "committed" in pilot("plan", "1", "dark-mode.md", "--evidence", "ok", ok=False)
    assert pilot.run["items"][0]["status"] == "doing"


def test_a_kept_plan_never_replaces_another(pilot, draft):
    (pilot.repo / ".subpowers" / "plans").mkdir()
    mine = put(pilot, "plans/dark-mode.md", "mine")
    pilot.start({**draft, "job": "plan"})
    pilot("add", "Plan it")
    planned(pilot)
    assert "another name" in pilot("plan", "1", "dark-mode.md", "--evidence", "ok", ok=False)
    assert mine.read_text() == "mine"


def test_only_planning_closes_an_item_with_a_plan(pilot, draft):
    pilot.start(draft)
    pilot("add", "Write")
    planned(pilot)
    assert "job" in pilot("plan", "1", "dark-mode.md", "--evidence", "ok", ok=False)
