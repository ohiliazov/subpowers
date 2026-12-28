"""The owner's own lists: the backlog, and the tasks of the work under way.

Both are Markdown in `.subpowers/` of the main checkout, which git ignores. No worktree has them, so what shipped is taken
off here, and only here.
"""

import os
import re

import contract as terms
import state
from state import Problem

FOLDER = ".subpowers"
PLANS = f"{FOLDER}/plans"
BULLET = re.compile(r"[-*+][ \t]+(?:\[(?P<box>[^\]])\](?:[ \t]+|$))?(?P<text>.*)")
HEADING = re.compile(r"(#{1,6})[ \t]+(.*?)[ \t#]*$")
FENCE = re.compile(r"(```+|~~~+)")
PLAN = re.compile(rf"\s+Plan:\s*{re.escape(PLANS)}/([^/\s]+\.md)\s*$")
NAMED = 10


class Entry:
    """One bullet at the left margin, with the lines that belong to it."""

    def __init__(self, start, found, section):
        self.start, self.end, self.section = start, start + 1, section
        self.box, self.text = found["box"], plain(found["text"])

    @property
    def open(self):
        return bool(self.text) and self.box in (None, " ")


def plain(text):
    return " ".join(text.split())


def path_of(root, kind):
    return root / terms.OWN[kind]


def load(path):
    """The lines with their endings, so that writing them back changes nothing else."""
    try:
        with open(path, encoding="utf-8", newline="") as file:
            return file.read().splitlines(keepends=True)
    except FileNotFoundError:
        raise Problem(f"{path} does not exist") from None
    except (OSError, UnicodeDecodeError) as error:
        raise Problem(f"{path} cannot be read: {error}") from error


def save(path, lines):
    state.write_text(path.resolve(), "".join(lines))


def entries(lines):
    found, section, fence, comment, inside = [], "", None, False, None
    for number, raw in enumerate(lines):
        text = raw.rstrip("\r\n")
        if comment:
            comment = "-->" not in text
            continue
        if fence:
            fence = None if text.strip().startswith(fence) else fence
            continue
        if not text.strip():
            continue
        if text[0] in " \t":
            if inside:
                inside.end = number + 1
        elif mark := FENCE.match(text):
            fence, inside = mark[1], None
        elif text.startswith("<!--"):
            comment, inside = "-->" not in text, None
        elif heading := HEADING.match(text):
            inside = None
            if len(heading[1]) <= 2:
                section = heading[2]
        elif bullet := BULLET.match(text):
            inside = Entry(number, bullet, section)
            found.append(inside)
        elif inside and inside.end == number:
            inside.end = number + 1  # a long line that was wrapped without indenting it
        else:
            inside = None
    return found


def waiting(kind, lines):
    """What is still to be done, in the owner's order."""
    return [each for each in entries(lines) if each.open and (kind == "backlog" or each.section.casefold() == "tasks")]


def find(root, kind, text):
    """Returns the lines of the file and the entry that reads like this."""
    lines = load(path_of(root, kind))
    left = waiting(kind, lines)
    for entry in left:
        if entry.text == plain(text):
            return lines, entry
    more = f"\n… and {len(left) - NAMED} more" if len(left) > NAMED else ""
    names = "\n".join(f"- {entry.text}" for entry in left[:NAMED]) or "nothing"
    raise Problem(f"{terms.OWN[kind]} has no open entry “{plain(text)}”. It has:\n{names}{more}")


def ready(root, kind):
    """Refuse a run on a list that holds no work, or on a plan the owner has not approved."""
    lines = load(path_of(root, kind))
    if kind == "active" and not any(re.match(r"Status:\s*approved\b", text) for text in lines):
        raise Problem(
            f"{terms.OWN[kind]} is not approved: the owner approves the plan first, then it says `Status: approved`"
        )
    if not waiting(kind, lines):
        raise Problem(f"{terms.OWN[kind]} holds no open work")


def remove(root, text, keep):
    """Delete a finished feature. A plan that waited with it moves to the folder `keep`."""
    lines, entry = find(root, "backlog", text)
    save(path_of(root, "backlog"), lines[: entry.start] + lines[entry.end :])
    for found in (PLAN.match(each) for each in lines[entry.start + 1 : entry.end]):
        if found and (root / PLANS / found[1]).is_file():
            keep.mkdir(parents=True, exist_ok=True)
            os.replace(root / PLANS / found[1], keep / found[1])


def tick(root, text):
    """Tick a task. Returns whether it was the last one."""
    lines, entry = find(root, "active", text)
    first = lines[entry.start]
    marker = re.match(r"[-*+][ \t]+", first)[0]
    rest = first[len(marker) :]
    lines[entry.start] = f"{marker}[x] " + (re.sub(r"^\[ \][ \t]+", "", rest) if entry.box else rest)
    save(path_of(root, "active"), lines)
    return not waiting("active", lines)


def finish_plan(root, keep):
    """A plan with nothing left moves to `keep`, and the feature it was for leaves the backlog."""
    path = path_of(root, "active")
    named = next((found[1] for text in load(path) if (found := re.match(r"Backlog:\s*(\S.*?)\s*$", text))), None)
    keep.parent.mkdir(parents=True, exist_ok=True)
    os.replace(path, keep)
    if named and path_of(root, "backlog").exists():
        remove(root, named, keep.parent)


def add_plan(root, source, text, name):
    """Keep a written plan beside the backlog. `text` is the backlog entry it is for, or None. Returns its place."""
    place = f"{PLANS}/{name}"
    target = root / place
    if target.exists():
        raise Problem(f"{place} is there already: give the file another name")
    lines, entry = find(root, "backlog", text) if text else (None, None)
    ignore = root / FOLDER / ".gitignore"
    if not ignore.exists():
        state.write_text(ignore, "*\n")
    state.write_text(target, source)
    if entry:
        last = lines[entry.end - 1]
        if not last.endswith("\n"):
            lines[entry.end - 1] = last + "\n"
        save(path_of(root, "backlog"), [*lines[: entry.end], f"  Plan: {place}\n", *lines[entry.end :]])
    return place
