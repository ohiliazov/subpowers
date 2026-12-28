#!/usr/bin/env python3
"""Prepare a project for a checkup: make its not-again/ folder and keep that folder out of git.

Safe to run again. Changes nothing outside not-again/. Python 3.9+, standard library only.

  init.py --project .
"""

import argparse
import subprocess
import sys
from pathlib import Path

FOLDER = "not-again"
OUTPUTS = ("report.md", "observations.md", "checks.md", "scores.csv")


def git(project, *args):
    try:
        return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return None


def prepare(project):
    """Return a problem to report, or None when the folder is ready."""
    folder = project / FOLDER
    if not project.is_dir():
        return f"{project} is not a folder"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        return f"{folder} must be an ordinary folder"
    inside = git(project, "rev-parse", "--is-inside-work-tree")
    in_repo = inside is not None and inside.returncode == 0 and inside.stdout.strip() == "true"
    if in_repo:
        listed = git(project, "ls-files", "--", FOLDER)
        if listed.returncode:
            return f"git could not list {folder}: {listed.stderr.strip()}"
        if listed.stdout.strip():
            return (
                f"git already tracks files in {FOLDER}/, so ignoring it would not keep them private:\n"
                f"{listed.stdout.rstrip()}\n"
                f"Old reports: untrack them with `git rm -r --cached {FOLDER}`, then run this again."
            )
    folder.mkdir(exist_ok=True)
    ignore = folder / ".gitignore"
    text = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    if "*" not in text.splitlines():
        ignore.write_text(text + ("\n" if text and not text.endswith("\n") else "") + "*\n", encoding="utf-8")
    if in_repo:
        exposed = [name for name in OUTPUTS if git(project, "check-ignore", "-q", f"{FOLDER}/{name}").returncode]
        if exposed:
            return f"{ignore} still lets git see {', '.join(exposed)}: remove the lines that start with `!`"
    return None


def main():
    parser = argparse.ArgumentParser(description="Prepare a project's private not-again/ folder.")
    parser.add_argument("--project", type=Path, default=Path("."))
    project = parser.parse_args().project.resolve()
    try:
        problem = prepare(project)
    except OSError as error:
        problem = str(error)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    print(f"Ready: {project / FOLDER} is ignored by git")
    return 0


if __name__ == "__main__":
    sys.exit(main())
