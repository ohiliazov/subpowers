import subprocess
import sys
from pathlib import Path

import pytest

INIT = Path(__file__).parent.parent / "skills" / "not-again" / "scripts" / "init.py"


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, text=True).stdout


def init(project):
    command = [sys.executable, str(INIT), "--project", str(project)]
    return subprocess.run(command, check=False, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    return tmp_path


def test_reports_are_ignored_and_the_project_is_untouched(repo):
    (repo / ".gitignore").write_text("dist/\n")
    git(repo, "add", ".gitignore")
    assert init(repo).returncode == 0
    (repo / "not-again" / "report.md").write_text("private")
    assert "not-again" not in git(repo, "status", "--porcelain", "--untracked-files=all")
    assert (repo / ".gitignore").read_text() == "dist/\n"


def test_running_twice_keeps_earlier_reports(repo):
    init(repo)
    (repo / "not-again" / "report.md").write_text("earlier")
    ignore = (repo / "not-again" / ".gitignore").read_text()
    assert init(repo).returncode == 0
    assert (repo / "not-again" / "report.md").read_text() == "earlier"
    assert (repo / "not-again" / ".gitignore").read_text() == ignore


def test_a_partial_ignore_file_is_completed(repo):
    (repo / "not-again").mkdir()
    (repo / "not-again" / ".gitignore").write_text("report.md")
    assert init(repo).returncode == 0
    assert (repo / "not-again" / ".gitignore").read_text() == "report.md\n*\n"


def test_an_exception_that_exposes_reports_is_refused(repo):
    (repo / "not-again").mkdir()
    (repo / "not-again" / ".gitignore").write_text("*\n!report.md\n")
    done = init(repo)
    assert done.returncode == 1
    assert "report.md" in done.stderr


def test_committed_files_are_named_and_left_alone(repo):
    (repo / "not-again").mkdir()
    (repo / "not-again" / "report.md").write_text("committed")
    git(repo, "add", ".")
    done = init(repo)
    assert done.returncode == 1
    assert "not-again/report.md" in done.stderr
    assert not (repo / "not-again" / ".gitignore").exists()


def test_a_project_in_a_subfolder_of_the_repository(repo):
    (repo / "app").mkdir()
    assert init(repo / "app").returncode == 0
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_a_folder_without_git_works(tmp_path):
    assert init(tmp_path).returncode == 0
    assert (tmp_path / "not-again" / ".gitignore").read_text() == "*\n"


def test_a_missing_project_or_a_link_is_refused(tmp_path):
    assert init(tmp_path / "missing").returncode == 1
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "not-again").symlink_to(tmp_path / "elsewhere")
    assert init(tmp_path).returncode == 1
    assert list((tmp_path / "elsewhere").iterdir()) == []
