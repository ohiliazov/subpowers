#!/usr/bin/env python3
"""PreToolUse: approval belongs to the owner, and a run does only what its contract allows.

This stops an agent's mistakes. It reads command text and tool names, so it is not a sandbox against hostile code.
"""

import re
import sys
from pathlib import Path

import contract as terms
import lists
import outward
import state
from autopilot import Run
from events import event, own, reply
from outward import ELSEWHERE
from shell import commands

GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
GIT_CHANGES = {
    *("add", "commit", "merge", "rebase", "reset", "checkout", "switch", "stash", "cherry-pick", "revert"),
    *("am", "apply", "pull", "restore", "clean", "rm", "mv"),
}
BRANCH_MOVES = {"-f", "--force", "-D", "-M", "-m", "-d", "--delete", "--move"}
PUSH_OPTIONS = {"-u", "--set-upstream", "-q", "--quiet", "-v", "--verbose", "--porcelain", "--progress"}
REMOTE_READS = {"-v", "--verbose", "show", "get-url", "update"}
OUTSIDER_MAY = {"status", "decide", "report", "resume"}
NOT_YOURS = "This run is over, or another session holds it now. Report what you have and end."
OWNERS = "This is the owner's checkout. Work in the item's worktree."
CLOSED_BY = "Items' worktrees are closed by `ship`, `block` or `fail`."
# `autopilot.py` put into a variable, an alias or a function, where its subcommand can no longer be seen.
RENAMED = re.compile(r"""=\s*["']?(?:python\S*\s+)?["']?[^"'\s;]*autopilot\.py|autopilot\.py["']?\s+["']?\$""")

CRASHES = (OSError, LookupError, TypeError, ValueError, AttributeError, RecursionError)


def subcommands(found):
    """What the commands ask of this plugin's own script."""
    asked = []
    for words, _ in found:
        if words[0] == "autopilot.py" or re.fullmatch(r"python[\d.]*", words[0]):
            asked += [after for word, after in zip(words, words[1:]) if Path(word).name == "autopilot.py"]
    return asked


def push_problem(words, contract, base):
    allowed = contract["allowed"]
    refs = [word for word in words if not word.startswith("-")][1:]
    plain = all(word in PUSH_OPTIONS for word in words if word.startswith("-"))

    def fits(ref):
        if ref == base:
            return "push" in allowed
        return "pull-request" in allowed and ref.startswith("on-autopilot/") and ":" not in ref

    if refs and plain and all(fits(ref) for ref in refs):
        return None
    ways = []
    if "push" in allowed:
        ways.append(f"`git push <remote> {base}`")
    if "pull-request" in allowed:
        ways.append("`git push <remote> on-autopilot/<branch>`")
    if not ways:
        return f"The contract does not allow pushing. {ELSEWHERE}"
    return f"The contract allows only {' and '.join(ways)}, and never by force."


def into_local_branch(word):
    """Whether a refspec of `git fetch` writes to a local branch."""
    if word.startswith("-") or "://" in word or "@" in word or ":" not in word:
        return False
    target = word.split(":", 1)[1]
    return bool(target) and not target.startswith("refs/remotes/")


class Shell:
    """Follows a shell command through its folders and holds each program against the contract."""

    def __init__(self, root, folder, contract, base):
        self.root, self.folder, self.contract, self.base = root, folder, contract, base
        self.worktrees = root / state.FOLDER / "worktrees"

    def place(self, raw):
        """The path a word names, or None when the text alone does not tell."""
        if raw == "~" or raw.startswith("~/"):
            raw = str(Path(raw).expanduser())
        if not raw or raw.startswith("~") or "$" in raw or "`" in raw:
            return None
        if self.folder is None and not Path(raw).is_absolute():
            return None
        return ((self.folder or Path("/")) / raw).resolve()

    def of_the_owner(self, folder):
        if folder is None or not folder.is_dir():
            return False
        top = state.git(folder, "rev-parse", "--show-toplevel", check=False)
        return bool(top) and Path(top).resolve() == self.root

    def git(self, words):
        rest, folder = words[1:], self.folder
        while rest and rest[0].startswith("-"):
            if rest[0] == "-C" and len(rest) > 1:
                folder = self.place(rest[1])
            rest = rest[2:] if rest[0] in GIT_VALUE else rest[1:]
        if not rest:
            return None
        name, options = rest[0], rest[1:]
        if name == "push":
            return push_problem(options, self.contract, self.base)
        if name == "send-email" or (name == "remote" and options and options[0] not in REMOTE_READS):
            return f"A run does not change remotes or send mail. {ELSEWHERE}"
        moves = name == "update-ref" or (name == "branch" and BRANCH_MOVES & set(options))
        if moves or (name in ("fetch", "pull") and any(into_local_branch(word) for word in options)):
            return "Branches move only through `ship`."
        if name == "worktree" and options[:1] in (["remove"], ["move"]):
            paths = [self.place(word) for word in options[1:] if not word.startswith("-")]
            return CLOSED_BY if any(path and path.parent == self.worktrees for path in paths) else None
        if name == "stash" and options[:1] in (["list"], ["show"]):
            return None
        return OWNERS if name in GIT_CHANGES and self.of_the_owner(folder) else None

    def file(self, path, remove=False):
        """Why this file may not be changed, or None."""
        if path is None:
            return None
        if remove and path.parent == self.worktrees:
            return CLOSED_BY
        if self.worktrees in path.parents or self.root not in (path, *path.parents):
            return None
        if self.root / state.FOLDER in (path, *path.parents):
            return "The run's state changes only through autopilot.py. Read it with `status`."
        if self.root / lists.FOLDER in (path, *path.parents):
            return "The backlog and the plan change only through `ship` and `plan`. Put ideas on the `for-you` list."
        return "This file is in the owner's checkout. Change it in the item's worktree."

    def changed(self, words):
        """The paths a program changes, and whether it takes them away."""
        name, rest = words[0], outward.positional(words)
        if name in ("rm", "mv", "rmdir"):
            return rest, True
        if name in ("touch", "tee", "truncate", "mkdir"):
            return rest, False
        if name in ("cp", "ln", "install"):
            return rest[-1:], False
        if name in ("sed", "perl") and any(re.match(r"-[a-zA-Z]*i|--in-place", word) for word in words[1:]):
            return [word for word in rest if (path := self.place(word)) and path.is_file()], False
        return [], False

    def one(self, words, files):
        """Every objection to one command, most telling first."""
        if words[0] == "git":
            yield self.git(words)
        elif words[0] in ("gh", "glab"):
            yield outward.gh(words, self.contract["allowed"])
            if "checkout" in words and self.of_the_owner(self.folder):
                yield OWNERS
        else:
            yield outward.program(words, self.contract["allowed"])
        for name in files:
            yield self.file(self.place(name))
        paths, remove = self.changed(words)
        for name in paths:
            yield self.file(self.place(name), remove)

    def problem(self, command):
        for words, files in commands(command):
            if words[0] == "cd":
                target = self.place(words[1]) if len(words) > 1 else Path.home()
                self.folder = target if target and target.is_dir() else None
            elif reason := next((each for each in self.one(words, files) if each), None):
                return reason
        return None


def run_problem(payload, root, contract, base, unattended):
    tool, inputs = payload.get("tool_name", ""), payload.get("tool_input") or {}
    shell = Shell(root, Path(payload.get("cwd") or root).resolve(), contract, base)
    if tool in ("Bash", "Monitor"):
        return shell.problem(str(inputs.get("command", "")))
    if tool in ("Edit", "Write", "NotebookEdit"):
        path = str(inputs.get("file_path") or inputs.get("notebook_path") or "")
        return shell.file((shell.folder / path).resolve())
    if tool in ("AskUserQuestion", "EnterPlanMode", "ExitPlanMode") and unattended:
        return "Nobody is watching this run. Decide, `log` it, and use `for-you` for what only the owner can do."
    if tool in ("RemoteTrigger", "SendToProject", "SendToProjectContext"):
        return f"The contract does not allow messages or remote work. {ELSEWHERE}"
    if tool.startswith("mcp__"):
        return outward.connector(tool, contract["allowed"])
    return None


def approval(payload, found):
    """Returns (decision, reason) for a command that would approve a contract."""
    if len(found) != 1:
        return "deny", "Run `approve` on its own, so the owner sees exactly what they agree to."
    if payload.get("agent_id"):
        return "deny", "Only the main session can ask the owner to approve a contract."
    words, session = found[0].words, payload.get("session_id")
    after = dict(zip(words, words[1:]))
    if after.get("--session") != session:
        return "deny", f"Use this session's id: --session {session}"
    run = Run(payload.get("cwd") or ".")
    digest = after.get("approve", "")
    if run.draft is None or len(digest) != 12 or not terms.digest(run.draft).startswith(digest):
        return "deny", "This is not the saved contract. Draft it again and use the number that prints."
    state.show(session, run.root, digest)
    return "ask", f"Start this autopilot run? It works without asking you again.\n{terms.summary(run.draft)}"


def of_this_plugin(payload, command):
    """Judges calls of autopilot.py itself. Returns a decision, or None when they are ordinary."""
    found = commands(command)
    asked = subcommands(found)
    if "stop" in asked:
        return "deny", "Only the owner stops a run, by typing `/autopilot:autopilot stop`."
    if "approve" in asked:
        return approval(payload, found)
    if RENAMED.search(command) and re.search(r"\b(approve|stop)\b", command):
        return "deny", "Write calls of autopilot.py out in full: `python3 <path>/autopilot.py <command> …`."
    return None


def held(payload, root, command):
    """Holds the call against this session's run, or against no permissions if the run ended or changed hands."""
    agent, nothing = payload.get("agent_id"), {"allowed": []}
    try:
        run = Run(root)
    except state.Problem:
        return run_problem(payload, root, nothing, "", unattended=False)
    if run.running and run.data["session"] == payload.get("session_id"):
        state.beat(run.folder)
        state.mark_agent(agent, root)
        return run_problem(payload, root, run.contract, run.data["base"], unattended=True)
    if not run.running and state.project_of_agent(agent) is None:
        return None
    if set(subcommands(commands(command))) - OUTSIDER_MAY:
        return NOT_YOURS
    problem = run_problem(payload, root, nothing, "", unattended=False)
    return f"{NOT_YOURS} {problem}" if problem else None


def judge(payload):
    command = ""
    if payload.get("tool_name") in ("Bash", "Monitor"):
        command = str((payload.get("tool_input") or {}).get("command", ""))
    if not payload.get("agent_id"):
        state.withdraw(payload.get("session_id"))  # an answer counts only for the call it was given to
    if "autopilot.py" in command and (found := of_this_plugin(payload, command)):
        return found
    root = own(payload) or state.project_of_agent(payload.get("agent_id"))
    if root is None or not root.is_dir():
        return None
    problem = held(payload, root, command)
    return ("deny", problem) if problem else None


def main():
    payload = event()
    try:
        found = judge(payload)
    except state.Problem as problem:
        found = ("deny", str(problem))
    except CRASHES as error:  # a crash would let the call through, and stopping calls is what this hook is for
        found = ("deny", f"autopilot's permission check failed, so it lets nothing through: {error!r}")
    if found:
        decision, reason = found
        answer = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
        reply({"hookSpecificOutput": answer})
    return 0


if __name__ == "__main__":
    sys.exit(main())
