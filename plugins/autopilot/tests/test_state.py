import json

import pytest
import state
from conftest import git


def test_the_folder_ignores_itself(repo):
    folder = state.prepare(repo)
    (folder / "run.json").write_text("{}")
    assert git(repo, "status", "--porcelain", "-uall") == ""


def test_preparing_twice_loses_nothing(repo):
    folder = state.prepare(repo)
    state.write(folder / "run.json", {"kept": True})
    state.prepare(repo)
    assert state.read(folder / "run.json") == {"kept": True}


def test_tracked_files_are_refused(repo):
    (repo / ".autopilot").mkdir()
    (repo / ".autopilot" / "notes.md").write_text("x")
    git(repo, "add", ".")
    with pytest.raises(state.Problem, match="notes.md"):
        state.prepare(repo)


def test_a_link_is_refused(repo, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (repo / ".autopilot").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(state.Problem):
        state.prepare(repo)


def test_a_worktree_shares_the_main_checkout_state(repo, tmp_path):
    git(repo, "worktree", "add", "-q", str(tmp_path / "side"), "-b", "side")
    assert state.main_checkout(tmp_path / "side") == repo


def test_outside_git_is_a_problem(tmp_path):
    with pytest.raises(state.Problem):
        state.main_checkout(tmp_path)


def test_a_failed_write_keeps_the_old_file(tmp_path):
    path = tmp_path / "run.json"
    state.write(path, {"n": 1})
    with pytest.raises(TypeError):
        state.write(path, {"n": object()})
    assert state.read(path) == {"n": 1}
    assert [p.name for p in tmp_path.iterdir()] == ["run.json"]


def test_a_damaged_file_is_named_and_a_missing_one_is_none(tmp_path):
    (tmp_path / "run.json").write_text("{half")
    with pytest.raises(state.Problem, match="run.json"):
        state.read(tmp_path / "run.json")
    assert state.read(tmp_path / "none.json") is None


def test_a_session_remembers_its_project(repo):
    state.remember("abc-1", repo)
    assert state.project_of("abc-1") == repo
    state.forget("abc-1")
    assert state.project_of("abc-1") is None


@pytest.mark.parametrize("session", ["", "../../etc", "a/b", None])
def test_an_odd_session_id_never_becomes_a_path(repo, session):
    assert state.project_of(session) is None
    with pytest.raises(state.Problem):
        state.remember(session, repo)


def test_the_run_is_alive_while_it_beats(repo):
    folder = state.prepare(repo)
    assert not state.alive(folder, now=1000)
    state.beat(folder, now=1000)
    assert state.alive(folder, now=1000 + state.STALE - 1)
    assert not state.alive(folder, now=1000 + state.STALE + 1)
    assert json.loads(json.dumps(state.last_beat(folder))) == 1000
