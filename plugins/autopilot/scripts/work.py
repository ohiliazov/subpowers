"""Worktrees, checks and landing. Never pushes, forces, or changes the owner's uncommitted files."""

import contextlib
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

import state
from state import Problem, git, git_ok

LINE = "on-autopilot/main"  # verified items collect here; the default branch follows by fast-forward
REMOVED = "on-autopilot/removed/"  # earlier lines, from before the owner removed something on them
TAIL = 40
NAMED = 5


class Work(NamedTuple):
    path: Path
    branch: str
    conflicts: list


class Checked(NamedTuple):
    passed: bool
    commit: str
    report: str
    goal_met: bool = False


class Kept(NamedTuple):
    text: str
    branch: str  # where unfinished work is, or "" when none is left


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


def busy(path, branch):
    """What the owner is in the middle of with this branch, during which git shows it as not checked out."""
    folder = Path(git(path, "rev-parse", "--absolute-git-dir"))
    for name, doing in (("rebase-merge/head-name", "rebase"), ("rebase-apply/head-name", "rebase")):
        if (folder / name).is_file() and (folder / name).read_text(encoding="utf-8").strip() == ref(branch):
            return doing
    start = folder / "BISECT_START"
    return "bisect" if start.is_file() and start.read_text(encoding="utf-8").strip() == branch else None


def advance(root, branch, new):
    """Fast-forward a branch, with its files where it is checked out. Returns why it has to wait, or None."""
    places = {path: name for path, name in worktrees(root).items() if path.is_dir()}
    for path in places:
        if doing := busy(path, branch):
            return f"a {doing} of {branch} is under way in {path}"
    for path in (path for path, name in places.items() if name == branch):
        if git(path, "status", "--porcelain", "-uno"):
            return f"{path} has uncommitted changes"
        if not git_ok(path, "merge", "-q", "--ff-only", "--no-overwrite-ignore", new):
            return f"files in {path} are in the way"
        return None
    git(root, "update-ref", "-m", "autopilot: verified work", ref(branch), new, git(root, "rev-parse", ref(branch)))
    return None


def seen(base):
    return f"refs/autopilot/seen/{base}"


def note_seen(root, base):
    """Remember how much of the default branch the line has, to notice when the owner takes some of it back."""
    git(root, "update-ref", seen(base), git(root, "merge-base", ref(LINE), ref(base)))


def taken_back(root, base):
    known = git_ok(root, "rev-parse", "--verify", "-q", seen(base))
    return known and exists(root, LINE) and not contains(root, ref(base), seen(base))


def set_aside(root, base):
    """When the owner removed or rewrote commits of the default branch, start the line again from what they kept.

    The old line stays on a branch of its own. Returns its name, or None when nothing was removed.
    """
    if not taken_back(root, base):
        return None
    old = git(root, "rev-parse", ref(LINE))
    if LINE in worktrees(root).values():
        raise Problem(f"{base} lost commits that {LINE} has, and {LINE} is checked out: switch that checkout away")
    aside = f"{REMOVED}{old[:10]}"
    if not exists(root, aside):
        git(root, "branch", "--no-track", aside, old)
    git(root, "update-ref", "-m", "autopilot: start again", ref(LINE), git(root, "rev-parse", ref(base)), old)
    note_seen(root, base)
    return aside


def refresh_line(root, base):
    """Bring the line of verified work up to the default branch where that needs no merge."""
    if not exists(root, LINE):
        git(root, "branch", "--no-track", LINE, ref(base))
    elif contains(root, ref(base), ref(LINE)):
        collect(root, git(root, "rev-parse", ref(base)))
    note_seen(root, base)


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


@contextlib.contextmanager
def clean(root, commit):
    """A worktree of exactly this commit, outside the checkout, so nothing the owner installed there is found."""
    folder = state.home() / "checks"
    folder.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(dir=folder, prefix=f"{root.name}-"))
    git(root, "worktree", "add", "-q", "--detach", str(path), commit)
    try:
        yield path
    finally:
        if path in worktrees(root):
            git(root, "worktree", "remove", "--force", str(path))


def clear_checks(root):
    """Remove what checks left behind when their process was killed."""
    for path in worktrees(root):
        if state.home() / "checks" in path.parents:
            git(root, "worktree", "remove", "--force", str(path))


def judge(path, commit, commands, goal, how):
    lines = []
    for command in commands:
        began = time.monotonic()
        code, tail = run_command(path, command, **how)
        if code is None:
            return Checked(False, commit, "\n".join([*lines, f"`{command}` took longer than {how['limit']:g} s", tail]))
        if code:
            return Checked(False, commit, "\n".join([*lines, f"`{command}` exited {code}", tail]))
        lines.append(f"`{command}` passed in {time.monotonic() - began:.0f} s")
    if left := dirty(path):
        return Checked(False, commit, "\n".join([*lines, f"The checks changed files, commit or ignore them:\n{left}"]))
    met = bool(goal) and run_command(path, goal, **how)[0] == 0
    return Checked(True, commit, "\n".join(lines), met)


def check_commit(root, commit, commands, goal, beat=lambda: None, limit=3600, every=30):
    with clean(root, commit) as path:
        return judge(path, commit, commands, goal, {"beat": beat, "limit": limit, "every": every})


def check(root, path, commands, goal=None, **how):
    """Run the checks on the commit in the worktree, in order, up to the first failure, then see if the goal is met."""
    if left := dirty(path):
        raise Problem(f"Commit the work first, checks run on a commit:\n{left}")
    found = check_commit(root, git(path, "rev-parse", "HEAD"), commands, goal, **how)
    if names := ignored(path):
        found = found._replace(report=f"{found.report}\nIgnored by git, so not in the commit: {names}")
    return found


def baseline(root, base, commands, goal=None, **how):
    """The checks on the starting point, and whether the goal is met there already."""
    refresh_line(root, base)
    return check_commit(root, git(root, "rev-parse", ref(LINE)), commands, goal, **how)


def land(root, base):
    """Fast-forward the default branch to the verified work, unless that would touch the owner's own changes."""
    new, old = git(root, "rev-parse", ref(LINE)), git(root, "rev-parse", ref(base))
    if taken_back(root, base):
        return Landed(new, False, f"{base} waits: commits that were on it have been removed")
    if contains(root, old, new):
        note_seen(root, base)
        return Landed(new, True, f"{base} has it")
    if not contains(root, new, old):
        return Landed(new, False, f"{base} has new commits of its own: the next item merges them first")
    if reason := advance(root, base, new):
        return Landed(new, False, f"{base} waits: {reason}")
    note_seen(root, base)
    return Landed(new, True, f"{base} moved to {new[:10]}")


def ready(root, path, base, verified):
    """The commit to ship, when it is checked work of the item's own that fits on the line."""
    if left := dirty(path):
        raise Problem(f"Commit the work first:\n{left}")
    head = git(path, "rev-parse", "HEAD")
    for aside in git(root, "for-each-ref", "--format=%(refname:short)", ref(REMOVED)).splitlines():
        if contains(root, head, ref(aside)) and not contains(root, ref(base), ref(aside)):
            raise Problem(
                f"This work builds on commits the owner removed from {base}. In the worktree, run "
                f"`git rebase --onto {LINE} {aside}`, then `check` again"
            )
    own = git(root, "rev-list", "--count", "--no-merges", head, f"^{ref(LINE)}", f"^{ref(base)}")
    if own == "0":
        raise Problem("There is nothing new to ship: `fail` the item and say why")
    if head != verified:
        raise Problem(f"The checks have not passed on {head[:10]}: run `check` first")
    if not contains(root, head, ref(LINE)):
        raise Problem(f"{LINE} moved on: `git merge {LINE}` in the worktree, then `check` again")
    return head


def collect(root, head):
    """Put a ready commit on the line of verified work. Doing it twice changes nothing."""
    if contains(root, ref(LINE), head):
        return
    if not contains(root, head, ref(LINE)):
        raise Problem(f"{LINE} moved on: `check` the item again")
    if reason := advance(root, LINE, head):
        raise Problem(f"{LINE} cannot move: {reason}")


def ignored(path):
    lines = git(path, "status", "--porcelain", "--ignored").splitlines()
    names = [line[3:] for line in lines if line.startswith("!! ")]
    more = f" and {len(names) - NAMED} more" if len(names) > NAMED else ""
    return ", ".join(names[:NAMED]) + more


def save_head(root, path, branch):
    """Commits made off the item's branch move onto it, or get a branch beside it when the two went apart."""
    head = git(path, "rev-parse", "HEAD")
    if contains(root, ref(LINE), head) or (exists(root, branch) and contains(root, ref(branch), head)):
        return None
    if not exists(root, branch) or contains(root, head, ref(branch)):
        git(root, "update-ref", "-m", "autopilot: keep work", ref(branch), head)
        return None
    name, count = f"{branch}-head", 1
    while exists(root, name):
        count += 1
        name = f"{branch}-head-{count}"
    git(root, "branch", "--no-track", name, head)
    return name


def close_work(root, path, branch, keep=False):
    """Remove a worktree. Unfinished work stays on its branch; work that cannot be saved stays where it is.

    A branch that holds nothing beyond the verified work goes too, unless it is to be kept.
    """
    git(root, "worktree", "prune")
    beside, lost = None, ""
    if path in worktrees(root) and path.is_dir():
        if dirty(path):
            saved = git_ok(path, "add", "-A") and git_ok(path, "commit", "-qm", "Unfinished autopilot work")
            if not saved or dirty(path):
                return Kept(f"unfinished work is left in {path}: it could not be committed", branch)
        beside = save_head(root, path, branch)
        if names := ignored(path):
            lost = f"; files ignored by git were not kept: {names}"
        git(root, "worktree", "remove", "--force", str(path))
    left = [name for name in (branch, beside) if name and exists(root, name)]
    if left == [branch] and contains(root, ref(LINE), ref(branch)):
        if not keep:
            drop(root, branch)
        left = []
    if not left:
        return Kept(f"nothing unfinished is left{lost}", "")
    return Kept(f"unfinished work is on {' and '.join(left)}{lost}", left[0])


def drop(root, branch):
    """Delete a branch that holds nothing beyond the verified work."""
    if exists(root, branch) and contains(root, ref(LINE), ref(branch)):
        git(root, "branch", "-D", branch)


def waiting(root, base):
    """How many verified commits the default branch does not have yet."""
    return int(git(root, "rev-list", "--count", f"{ref(base)}..{ref(LINE)}")) if exists(root, LINE) else 0
