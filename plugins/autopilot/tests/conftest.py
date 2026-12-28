import contextlib
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


def git(folder, *args):
    done = subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def in_process(main, *words, text="", cwd=None):
    """Run a script's main() with its own input and folder. Returns the exit code and what it printed."""
    out, before, stdin = io.StringIO(), Path.cwd(), sys.stdin
    sys.stdin = io.StringIO(text)
    os.chdir(cwd or before)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main(*words)
    finally:
        os.chdir(before)
        sys.stdin = stdin
    return code, out.getvalue()


@pytest.fixture(autouse=True)
def hermetic(monkeypatch, tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("XDG_STATE_HOME", str(home / "state"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    (home / "gitconfig").write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n"
    )


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "shop"
    folder.mkdir()
    git(folder, "init", "-q")
    (folder / "app.txt").write_text("one\n")
    git(folder, "add", ".")
    git(folder, "commit", "-qm", "Start")
    return folder.resolve()


@pytest.fixture
def draft():
    return {
        "goal": "The todo list is done",
        "job": "implement",
        "source": {"kind": "file", "location": "todo.txt"},
        "checks": ["test -f app.txt"],
    }
