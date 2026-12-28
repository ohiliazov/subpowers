"""Where a run keeps its state: a private folder in the main checkout that git ignores."""

import contextlib
import fcntl
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

FOLDER = ".autopilot"
STALE = 45 * 60
SESSION = re.compile(r"[A-Za-z0-9_-]{1,128}")


class Problem(Exception):
    """Something the caller has to be told, in words meant for them."""


def git(folder, *args, check=True):
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, check=False)
    if check and done.returncode:
        raise Problem(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def git_ok(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, check=False).returncode == 0


def main_checkout(folder):
    """The repository's first worktree, whichever of its worktrees `folder` is in."""
    if not Path(folder).is_dir() or not git_ok(folder, "rev-parse", "--git-dir"):
        raise Problem(f"{folder} is not in a git repository")
    first = git(folder, "worktree", "list", "--porcelain").split("\n\n")[0].splitlines()
    if "bare" in first:
        raise Problem("a bare repository has no checkout to work from")
    return Path(first[0][len("worktree ") :]).resolve()


def prepare(root):
    folder = root / FOLDER
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise Problem(f"{folder} must be an ordinary folder")
    if tracked := git(root, "ls-files", "--", FOLDER):
        raise Problem(f"git already tracks files in {FOLDER}/, which must stay private:\n{tracked}")
    folder.mkdir(exist_ok=True)
    ignore = folder / ".gitignore"
    if not ignore.exists() or ignore.read_text(encoding="utf-8") != "*\n":
        ignore.write_text("*\n", encoding="utf-8")
    return folder


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def write(path, data):
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise Problem(f"{path} cannot be read: {error}") from error
    if not isinstance(data, dict):
        raise Problem(f"{path} cannot be read: it does not hold an object")
    return data


@contextlib.contextmanager
def locked(folder):
    """One command at a time changes a project's state."""
    with open(folder / ".lock", "w", encoding="utf-8") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def beat(folder, now=None):
    path = folder / "heartbeat"
    path.touch()
    moment = time.time() if now is None else now
    os.utime(path, (moment, moment))


def last_beat(folder):
    try:
        return (folder / "heartbeat").stat().st_mtime
    except FileNotFoundError:
        return None


def alive(folder, now=None):
    last = last_beat(folder)
    return last is not None and (time.time() if now is None else now) - last <= STALE


def session_file(session):
    if not isinstance(session, str) or not SESSION.fullmatch(session):
        return None
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "autopilot" / f"{session}.json"


def remember(session, root):
    """Hooks find a run by its session, since a session's folder can change while it works."""
    path = session_file(session)
    if path is None:
        raise Problem(f"{session!r} is not a session id")
    write(path, {"project": str(root)})


def forget(session):
    if path := session_file(session):
        path.unlink(missing_ok=True)


def project_of(session):
    path = session_file(session)
    known = read(path) if path else None
    return Path(known["project"]) if known else None
