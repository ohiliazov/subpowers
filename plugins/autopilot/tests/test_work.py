import shutil

import pytest
import state
import work
from conftest import git

CHECKS = ["test -f app.txt"]


@pytest.fixture
def folder(repo):
    return state.prepare(repo)


def open_item(repo, folder, name="run1/1"):
    return work.open_work(repo, folder, work.base_branch(repo), name)


def commit(path, name="new.txt", text="new\n", message="Add"):
    (path / name).write_text(text)
    git(path, "add", ".")
    git(path, "commit", "-qm", message)
    return git(path, "rev-parse", "HEAD")


def verified(path, checks=CHECKS):
    result = work.check(state.main_checkout(path), path, checks)
    assert result.passed
    return result.commit


def ship(repo, opened, base="main"):
    work.collect(repo, work.ready(repo, opened.path, base, verified(opened.path)))
    return work.land(repo, base)


def test_verified_work_lands_on_the_checked_out_branch(repo, folder):
    opened = open_item(repo, folder)
    head = commit(opened.path)
    landed = ship(repo, opened)
    assert landed.on_base and landed.commit == head
    assert git(repo, "rev-parse", "main") == head
    assert (repo / "new.txt").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_the_owner_checkout_is_untouched_until_then(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path)
    assert not (repo / "new.txt").exists()
    assert git(repo, "status", "--porcelain", "-uall") == ""


def test_checks_count_only_for_the_commit_they_ran_on(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path)
    old = verified(opened.path)
    commit(opened.path, "later.txt")
    with pytest.raises(state.Problem, match="check"):
        work.ready(repo, opened.path, "main", old)
    with pytest.raises(state.Problem, match="check"):
        work.ready(repo, opened.path, "main", None)


def test_uncommitted_work_is_neither_checked_nor_shipped(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path)
    done = verified(opened.path)
    (opened.path / "left.txt").write_text("x")
    with pytest.raises(state.Problem, match="[Cc]ommit"):
        work.check(repo, opened.path, CHECKS)
    with pytest.raises(state.Problem, match="[Cc]ommit"):
        work.ready(repo, opened.path, "main", done)


def test_nothing_new_cannot_ship(repo, folder):
    opened = open_item(repo, folder)
    with pytest.raises(state.Problem, match="nothing"):
        ship(repo, opened)


def test_a_failing_check_stops_there_and_shows_its_output(repo, folder):
    opened = open_item(repo, folder)
    result = work.check(repo, opened.path, ["echo broken; exit 3", "touch never.txt"])
    assert not result.passed
    assert "exited 3" in result.report and "broken" in result.report
    assert not (opened.path / "never.txt").exists()


def test_a_check_that_changes_files_does_not_pass(repo, folder):
    opened = open_item(repo, folder)
    result = work.check(repo, opened.path, ["echo changed >> app.txt"])
    assert not result.passed and "app.txt" in result.report


def test_a_check_that_hangs_is_ended(repo, folder):
    opened = open_item(repo, folder)
    beats = []
    result = work.check(repo, opened.path, ["sleep 30"], beat=lambda: beats.append(1), limit=0.5, every=0.1)
    assert not result.passed and "longer than" in result.report
    assert beats


def test_uncommitted_owner_work_is_kept_and_the_landing_waits(repo, folder):
    (repo / "app.txt").write_text("mine\n")
    opened = open_item(repo, folder)
    head = commit(opened.path)
    landed = ship(repo, opened)
    assert not landed.on_base and "uncommitted" in landed.note
    assert (repo / "app.txt").read_text() == "mine\n"
    assert git(repo, "rev-parse", work.LINE) == head
    assert work.waiting(repo, "main") == 1
    git(repo, "checkout", "--", "app.txt")
    assert work.land(repo, "main").on_base
    assert work.waiting(repo, "main") == 0


def test_an_untracked_owner_file_in_the_way_is_kept(repo, folder):
    (repo / "new.txt").write_text("mine\n")
    opened = open_item(repo, folder)
    commit(opened.path)
    assert not ship(repo, opened).on_base
    assert (repo / "new.txt").read_text() == "mine\n"


def test_an_ignored_owner_file_in_the_way_is_kept(repo, folder):
    commit(repo, ".gitignore", ".env\n")
    (repo / ".env").write_text("mine\n")
    opened = open_item(repo, folder)
    (opened.path / ".env").write_text("theirs\n")
    git(opened.path, "add", "-f", ".env")
    git(opened.path, "commit", "-qm", "Add env")
    assert not ship(repo, opened).on_base
    assert (repo / ".env").read_text() == "mine\n"


def test_new_owner_commits_are_merged_into_the_next_item(repo, folder):
    first = open_item(repo, folder)
    commit(first.path)
    commit(repo, "owner.txt")
    assert not ship(repo, first).on_base
    second = open_item(repo, folder, "run1/2")
    assert (second.path / "owner.txt").exists() and (second.path / "new.txt").exists()
    commit(second.path, "more.txt")
    assert ship(repo, second).on_base
    assert (repo / "new.txt").exists() and (repo / "more.txt").exists()


def test_a_conflict_is_handed_to_the_item(repo, folder):
    first = open_item(repo, folder)
    commit(first.path, "app.txt", "theirs\n")
    commit(repo, "app.txt", "mine\n")
    ship(repo, first)
    second = open_item(repo, folder, "run1/2")
    assert second.conflicts == ["app.txt"]


def test_another_branch_checked_out_is_left_alone(repo, folder):
    git(repo, "checkout", "-qb", "feature")
    opened = open_item(repo, folder)
    head = commit(opened.path)
    assert ship(repo, opened).on_base
    assert git(repo, "rev-parse", "main") == head
    assert git(repo, "branch", "--show-current") == "feature"
    assert not (repo / "new.txt").exists()


@pytest.mark.parametrize("name", ["master", "trunk"])
def test_the_default_branch_is_found(repo, folder, name):
    git(repo, "branch", "-m", name)
    assert work.base_branch(repo) == name


def test_the_remote_says_which_branch_is_default(repo, tmp_path):
    git(repo, "branch", "develop")
    git(repo, "clone", "-q", "--bare", ".", str(tmp_path / "remote.git"))
    git(tmp_path / "remote.git", "symbolic-ref", "HEAD", "refs/heads/develop")
    git(repo, "clone", "-q", str(tmp_path / "remote.git"), str(tmp_path / "copy"))
    git(tmp_path / "copy", "checkout", "-qb", "main")
    assert work.base_branch(tmp_path / "copy") == "develop"


def test_a_repository_without_commits_is_a_problem(tmp_path):
    git(tmp_path, "init", "-q")
    with pytest.raises(state.Problem):
        work.base_branch(tmp_path)


def test_closing_keeps_unfinished_work_on_its_branch(repo, folder):
    opened = open_item(repo, folder)
    (opened.path / "half.txt").write_text("half")
    note = work.close_work(repo, opened.path, opened.branch)
    assert not opened.path.exists()
    assert opened.branch in note.text
    assert "half.txt" in git(repo, "ls-tree", "--name-only", opened.branch)
    again = open_item(repo, folder)
    assert (again.path / "half.txt").exists()


def test_closing_shipped_work_removes_its_branch(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path)
    ship(repo, opened)
    work.close_work(repo, opened.path, opened.branch)
    assert git(repo, "branch", "--list", opened.branch) == ""


def test_work_that_cannot_be_saved_is_left_in_place(repo, folder):
    hook = repo / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    opened = open_item(repo, folder)
    (opened.path / "half.txt").write_text("half")
    note = work.close_work(repo, opened.path, opened.branch)
    assert (opened.path / "half.txt").exists() and str(opened.path) in note.text


def test_the_baseline_runs_apart_and_cleans_up(repo, folder):
    checked = work.baseline(repo, "main", CHECKS)
    assert checked.passed and not checked.goal_met
    assert work.baseline(repo, "main", ["touch built", "rm built"], "test -f app.txt").goal_met
    assert not work.baseline(repo, "main", ["true"], "test -f none.txt").goal_met
    checked = work.baseline(repo, "main", ["false"], "true")
    assert not checked.passed and not checked.goal_met
    assert git(repo, "worktree", "list").count("\n") == 0


# -- work that must not get lost


def test_commits_on_a_detached_head_are_kept(repo, folder):
    opened = open_item(repo, folder)
    git(opened.path, "checkout", "-q", "--detach")
    head = commit(opened.path)
    kept = work.close_work(repo, opened.path, opened.branch)
    assert kept.branch == opened.branch and git(repo, "rev-parse", opened.branch) == head


def test_commits_beside_the_item_branch_are_kept(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path, "one.txt")
    git(opened.path, "checkout", "-q", "--detach", "HEAD~1")
    head = commit(opened.path, "two.txt")
    kept = work.close_work(repo, opened.path, opened.branch)
    assert "one.txt" in git(repo, "ls-tree", "--name-only", opened.branch)
    assert git(repo, "rev-parse", f"{opened.branch}-head") == head and f"{opened.branch}-head" in kept.text


def test_commits_on_a_branch_of_the_agent_are_named(repo, folder):
    opened = open_item(repo, folder)
    git(opened.path, "checkout", "-qb", "fix/a")
    head = commit(opened.path)
    assert work.close_work(repo, opened.path, opened.branch).branch == opened.branch
    assert git(repo, "rev-parse", opened.branch) == head == git(repo, "rev-parse", "fix/a")


def test_ignored_files_are_named_before_and_after_they_go(repo, folder):
    commit(repo, ".gitignore", "notes/\n")
    opened = open_item(repo, folder)
    commit(opened.path)
    (opened.path / "notes").mkdir()
    (opened.path / "notes" / "r.md").write_text("findings")
    assert "notes/" in work.check(repo, opened.path, CHECKS).report
    assert "notes/" in work.close_work(repo, opened.path, opened.branch).text


def test_a_worktree_somebody_deleted_can_still_be_closed(repo, folder):
    opened = open_item(repo, folder)
    head = commit(opened.path)
    shutil.rmtree(opened.path)
    assert work.close_work(repo, opened.path, opened.branch).branch == opened.branch
    assert git(repo, "rev-parse", opened.branch) == head


# -- checks


def test_checks_see_only_the_commit(repo, folder):
    commit(repo, ".gitignore", "installed\n")
    (repo / "installed").write_text("")
    opened = open_item(repo, folder)
    commit(opened.path)
    (opened.path / "installed").write_text("")
    looks = "d=$PWD; while [ $d != / ]; do test -f $d/installed && exit 0; d=$(dirname $d); done; exit 1"
    assert not work.check(repo, opened.path, [looks]).passed
    assert git(repo, "worktree", "list").count("\n") == 1


def test_the_goal_is_judged_on_the_checked_commit(repo, folder):
    opened = open_item(repo, folder)
    commit(opened.path)
    assert work.check(repo, opened.path, CHECKS, "test -f new.txt").goal_met
    assert not work.check(repo, opened.path, ["false"], "test -f new.txt").goal_met


# -- landing around the owner


def test_work_the_owner_removed_does_not_come_back(repo, folder):
    first = open_item(repo, folder)
    commit(first.path)
    ship(repo, first)
    second = open_item(repo, folder, "run1/2")
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    assert not work.land(repo, "main").on_base
    aside = work.set_aside(repo, "main")
    assert "new.txt" in git(repo, "ls-tree", "--name-only", aside)
    assert work.land(repo, "main").on_base and not (repo / "new.txt").exists()
    commit(second.path, "more.txt")
    with pytest.raises(state.Problem, match="rebase --onto"):
        ship(repo, second)
    git(second.path, "rebase", "-q", "--onto", work.LINE, aside)
    assert ship(repo, second).on_base
    assert (repo / "more.txt").exists() and not (repo / "new.txt").exists()
    assert work.set_aside(repo, "main") is None


def test_a_commit_the_owner_dropped_themselves_does_not_come_back(repo, folder):
    commit(repo, "owner.txt")
    open_item(repo, folder)
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    assert work.set_aside(repo, "main")
    work.land(repo, "main")
    assert not (repo / "owner.txt").exists()


def test_landing_waits_for_a_rebase_of_the_owner(repo, folder, monkeypatch):
    commit(repo, "a.txt")
    commit(repo, "b.txt")
    opened = open_item(repo, folder)
    commit(opened.path)
    monkeypatch.setenv("GIT_SEQUENCE_EDITOR", "sed -i.bak s/^pick/edit/")
    git(repo, "rebase", "-q", "-i", "HEAD~1")
    git(repo, "commit", "-q", "--amend", "-m", "Reworded")
    landed = ship(repo, opened)
    assert not landed.on_base and "rebase" in landed.note
    git(repo, "rebase", "--continue")
    assert git(repo, "log", "-1", "--format=%s", "main") == "Reworded"


def test_landing_waits_for_a_bisect_of_the_owner(repo, folder):
    commit(repo, "a.txt")
    commit(repo, "b.txt")
    opened = open_item(repo, folder)
    commit(opened.path)
    git(repo, "bisect", "start", "main", "main~2")
    assert not ship(repo, opened).on_base


def test_the_line_moves_with_its_files_when_the_owner_has_it_open(repo, folder):
    git(repo, "branch", work.LINE)
    git(repo, "checkout", "-q", work.LINE)
    opened = open_item(repo, folder)
    commit(opened.path)
    assert ship(repo, opened).on_base
    assert git(repo, "status", "--porcelain") == "" and (repo / "new.txt").exists()
    (repo / "app.txt").write_text("mine\n")
    second = open_item(repo, folder, "run1/2")
    commit(second.path, "more.txt")
    with pytest.raises(state.Problem, match="uncommitted"):
        ship(repo, second)


def test_merging_the_owner_commits_is_not_work(repo, folder):
    first = open_item(repo, folder)
    commit(first.path)
    commit(repo, "owner.txt")
    ship(repo, first)
    second = open_item(repo, folder, "run1/2")
    with pytest.raises(state.Problem, match="nothing"):
        ship(repo, second)
