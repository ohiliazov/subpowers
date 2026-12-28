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

import process

FOLDER = ".autopilot"
STALE = 45 * 60
KEPT = 30 * 24 * 3600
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
    """A sign of life of the session that holds the run, with the process that gave it."""
    path = folder / "heartbeat"
    write(path, process.current() or {})
    if now is not None:
        os.utime(path, (now, now))


def last_beat(folder):
    try:
        return (folder / "heartbeat").stat().st_mtime
    except FileNotFoundError:
        return None


def seen(folder):
    """Whether the process behind the last sign of life is there: True, False, or None when that cannot be told."""
    try:
        text = (folder / "heartbeat").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    return process.found(read(folder / "heartbeat")) if text else None  # an empty one names no process


def alive(folder, now=None):
    last = last_beat(folder)
    if last is None or seen(folder) is False:
        return False
    return (time.time() if now is None else now) - last <= STALE


def home():
    """What belongs to sessions and not to a project, and the worktrees checks run in."""
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base).resolve() / "autopilot"


def record(kind, name):
    """The file for a session or agent, or None when that is no id we would use as a file name."""
    if not isinstance(name, str) or not SESSION.fullmatch(name):
        return None
    return home() / kind / f"{name}.json"


def note(kind, name, data):
    path = record(kind, name)
    if path is None:
        raise Problem(f"{name!r} is not an id")
    write(path, data)


def drop(kind, name):
    if path := record(kind, name):
        path.unlink(missing_ok=True)


def project_in(kind, name):
    path = record(kind, name)
    known = read(path) if path else None
    return Path(known["project"]) if known else None


def remember(session, root):
    """Hooks find a run by its session, since a session's folder can change while it works."""
    note("sessions", session, {"project": str(root)})
    old = time.time() - KEPT
    for path in (home() / "agents").glob("*.json"):
        with contextlib.suppress(FileNotFoundError):  # another session may tidy up at the same moment
            if path.stat().st_mtime < old:
                path.unlink()


def forget(session):
    drop("sessions", session)


def project_of(session):
    return project_in("sessions", session)


def mark_agent(agent, root):
    """An agent that worked for a run stays under its rules when the run ends or changes hands."""
    path = record("agents", agent)
    if path and not path.exists():
        write(path, {"project": str(root)})


def project_of_agent(agent):
    return project_in("agents", agent)


def show(session, root, digest):
    """The owner is being asked about this contract. Good for one start, by this session, of exactly this contract."""
    note("shown", session, {"project": str(root), "digest": digest})


def shown(session, root, digest):
    """Whether the owner was asked about it. Uses the record up."""
    path = record("shown", session)
    known = read(path) if path else None
    drop("shown", session)
    return known == {"project": str(root), "digest": digest}


def withdraw(session):
    drop("shown", session)
