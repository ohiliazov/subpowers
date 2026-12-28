"""Worktrees, checks and landing. Never pushes, forces, or changes the owner's uncommitted files."""

import contextlib
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from state import Problem, git, git_ok

LINE = "on-autopilot/main"  # verified items collect here; the default branch follows by fast-forward
TAIL = 40


class Work(NamedTuple):
    path: Path
    branch: str
    conflicts: list


class Checked(NamedTuple):
    passed: bool
    commit: str
    report: str


class Landed(NamedTuple):
    commit: str
    on_base: bool
    note: str


def ref(branch):
    return f"refs/heads/{branch}"


def exists(root, branch):
    return git_ok(root, "rev-parse", "--verify", "-q", ref(branch))


def contains(root, new, old):
    return git_ok(root, "merge-base", "--is-ancestor", old, new)


def base_branch(root):
    if not git_ok(root, "rev-parse", "--verify", "-q", "HEAD"):
        raise Problem("the repository has no commits yet")
    remote = git(root, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD", check=False)
    for name in (remote.split("/", 1)[-1], "main", "master", git(root, "branch", "--show-current")):
        if name and exists(root, name):
            return name
    raise Problem("the default branch cannot be found: check out the branch that finished work should reach")


def worktrees(root):
    found = {}
    for block in git(root, "worktree", "list", "--porcelain").split("\n\n"):
        lines = block.splitlines()
        branch = next((line[len("branch refs/heads/") :] for line in lines if line.startswith("branch ")), None)
        found[Path(lines[0][len("worktree ") :])] = branch
    return found


def dirty(path):
    return git(path, "status", "--porcelain")


def refresh_line(root, base):
    """Bring the line of verified work up to the default branch where that needs no merge."""
    if not exists(root, LINE):
        git(root, "branch", "--no-track", LINE, ref(base))
    elif contains(root, ref(base), ref(LINE)):
        git(root, "update-ref", ref(LINE), git(root, "rev-parse", ref(base)), git(root, "rev-parse", ref(LINE)))


def merge(path, branch):
    """Merge into the worktree. Returns the files in conflict, left there for the item to settle."""
    if contains(path, "HEAD", ref(branch)) or git_ok(path, "merge", "-q", "--no-edit", ref(branch)):
        return []
    if conflicts := git(path, "diff", "--name-only", "--diff-filter=U").splitlines():
        return conflicts
    git_ok(path, "merge", "--abort")
    raise Problem(f"{branch} could not be merged into {path}")


def open_work(root, folder, base, name):
    branch, path = f"on-autopilot/{name}", folder / "worktrees" / name.replace("/", "-")
    git(root, "worktree", "prune")
    refresh_line(root, base)
    if path not in worktrees(root):
        if path.exists():
            raise Problem(f"{path} is in the way: it is not a worktree of this repository")
        new = [] if exists(root, branch) else ["--no-track", "-b", branch]
        git(root, "worktree", "add", "-q", *new, str(path), LINE if new else branch)
    if conflicts := git(path, "diff", "--name-only", "--diff-filter=U").splitlines():
        return Work(path, branch, conflicts)
    if dirty(path):
        return Work(path, branch, [])
    return Work(path, branch, merge(path, LINE) or merge(path, base))


def run_command(path, command, beat, limit, every):
    """Returns the exit code, or None when it ran out of time, and the end of the output."""
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            command,
            shell=True,
            cwd=path,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        end = time.monotonic() + limit
        code = None
        try:
            while code is None and time.monotonic() < end:
                beat()
                with contextlib.suppress(subprocess.TimeoutExpired):
                    code = process.wait(timeout=min(every, max(end - time.monotonic(), 0.01)))
        finally:
            if code is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        output.seek(0)
        text = output.read().decode("utf-8", errors="replace")
    return code, "\n".join(text.splitlines()[-TAIL:])


def check(path, commands, beat=lambda: None, limit=3600, every=30):
    """Run the checks on the commit in the worktree, in order, up to the first failure."""
    if left := dirty(path):
        raise Problem(f"Commit the work first, checks run on a commit:\n{left}")
    commit = git(path, "rev-parse", "HEAD")
    lines = []
    for command in commands:
        began = time.monotonic()
        code, tail = run_command(path, command, beat, limit, every)
        if code is None:
            return Checked(False, commit, "\n".join([*lines, f"`{command}` took longer than {limit:g} s", tail]))
        if code:
            return Checked(False, commit, "\n".join([*lines, f"`{command}` exited {code}", tail]))
        lines.append(f"`{command}` passed in {time.monotonic() - began:.0f} s")
    if left := dirty(path):
        return Checked(False, commit, "\n".join([*lines, f"The checks changed files, commit or ignore them:\n{left}"]))
    if git(path, "rev-parse", "HEAD") != commit:
        return Checked(False, commit, "\n".join([*lines, "The commit changed while the checks ran"]))
    return Checked(True, commit, "\n".join(lines))


def passes(path, command, beat=lambda: None, limit=3600, every=30):
    return run_command(path, command, beat, limit, every)[0] == 0


def baseline(root, folder, base, commands, goal=None, **how):
    """The checks on the starting point, in a worktree of its own like every item's, and whether the goal is met."""
    refresh_line(root, base)
    path = folder / "worktrees" / "baseline"
    git(root, "worktree", "prune")
    if path in worktrees(root):
        git(root, "worktree", "remove", "--force", str(path))
    git(root, "worktree", "add", "-q", "--detach", str(path), LINE)
    try:
        checked = check(path, commands, **how)
        return checked, bool(goal) and checked.passed and passes(path, goal, **how)
    finally:
        git(root, "worktree", "remove", "--force", str(path))


def land(root, base):
    """Fast-forward the default branch to the verified work, unless that would touch the owner's own changes."""
    new, old = git(root, "rev-parse", ref(LINE)), git(root, "rev-parse", ref(base))
    if contains(root, old, new):
        return Landed(new, True, f"{base} has it")
    if not contains(root, new, old):
        return Landed(new, False, f"{base} has new commits of its own: the next item merges them first")
    for path, branch in worktrees(root).items():
        if branch != base:
            continue
        if git(path, "status", "--porcelain", "-uno"):
            return Landed(new, False, f"{base} waits: {path} has uncommitted changes")
        if not git_ok(path, "merge", "-q", "--ff-only", "--no-overwrite-ignore", new):
            return Landed(new, False, f"{base} waits: files in {path} are in the way")
        return Landed(new, True, f"{base} moved to {new[:10]}")
    git(root, "update-ref", "-m", "autopilot: verified work", ref(base), new, old)
    return Landed(new, True, f"{base} moved to {new[:10]}")


def ship(root, path, base, verified):
    if left := dirty(path):
        raise Problem(f"Commit the work first:\n{left}")
    head, line = git(path, "rev-parse", "HEAD"), git(root, "rev-parse", ref(LINE))
    if head == line:
        raise Problem("There is nothing new to ship: `fail` the item and say why")
    if head != verified:
        raise Problem(f"The checks have not passed on {head[:10]}: run `check` first")
    if not contains(root, head, line):
        raise Problem(f"{LINE} moved on: `git merge {LINE}` in the worktree, then `check` again")
    git(root, "update-ref", "-m", "autopilot: verified work", ref(LINE), head, line)
    return land(root, base)


def close_work(root, path, branch):
    """Remove a worktree. Unfinished work stays on its branch; work that cannot be saved stays where it is."""
    if path in worktrees(root):
        if dirty(path):
            saved = git_ok(path, "add", "-A") and git_ok(path, "commit", "-qm", "Unfinished autopilot work")
            if not saved or dirty(path):
                return f"unfinished work is left in {path}: it could not be committed"
        git(root, "worktree", "remove", "--force", str(path))
    if not exists(root, branch):
        return "nothing was left to keep"
    if contains(root, ref(LINE), ref(branch)):
        git(root, "branch", "-D", branch)
        return "nothing unfinished is left"
    return f"unfinished work is on {branch}"


def drop_shipped(root, path, branch):
    """Remove the worktree and branch of an item whose commit is on the line of verified work."""
    if path in worktrees(root):
        git(root, "worktree", "remove", "--force", str(path))
    if exists(root, branch) and contains(root, ref(LINE), ref(branch)):
        git(root, "branch", "-D", branch)


def waiting(root, base):
    """How many verified commits the default branch does not have yet."""
    return int(git(root, "rev-list", "--count", f"{ref(base)}..{ref(LINE)}")) if exists(root, LINE) else 0
