#!/usr/bin/env python3
"""PreToolUse: approval belongs to the owner, and a run does only what its contract allows.

This stops an agent's mistakes. It reads command text and tool names, so it is not a sandbox against hostile code.
"""

import re
import sys
from pathlib import Path

import contract as terms
import state
from autopilot import Run
from events import event, own, reply
from shell import programs, tokens

ELSEWHERE = "Note it with `for-you` and carry on."
GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
GIT_CHANGES = {
    *("commit", "merge", "rebase", "reset", "checkout", "switch", "stash", "cherry-pick", "revert"),
    *("am", "apply", "pull", "restore", "clean", "rm", "mv"),
}
PUSH_OPTIONS = {"-u", "--set-upstream", "-q", "--quiet", "-v", "--verbose", "--porcelain", "--progress"}
GH_READS = {"list", "view", "status", "diff", "checks", "search", "watch", "browse"}
JIRA_READS = {"list", "view", "search", "get", "me", "help"}
ACTS = {
    "npm": {"publish"},
    "pnpm": {"publish"},
    "yarn": {"publish"},
    "bun": {"publish"},
    "uv": {"publish"},
    "poetry": {"publish"},
    "twine": {"upload"},
    "cargo": {"publish"},
    "gem": {"push"},
    "docker": {"push"},
    "podman": {"push"},
    "kubectl": {"apply", "create", "delete", "patch", "replace", "scale", "rollout", "set", "edit", "exec"},
    "helm": {"install", "upgrade", "uninstall", "rollback"},
    "terraform": {"apply", "destroy", "import"},
    "tofu": {"apply", "destroy", "import"},
    "pulumi": {"up", "destroy"},
}
OUTSIDE = {
    *("ssh", "scp", "sftp", "vercel", "netlify", "fly", "flyctl", "wrangler", "heroku", "firebase", "serverless"),
    *("mail", "sendmail", "ansible-playbook"),
}
RUNNERS = {"make", "just", "task", "npm", "pnpm", "yarn", "bun", "rake", "invoke"}
CURL_SENDS = {"--data", "--data-raw", "--data-binary", "--data-urlencode", "--json", "--form", "--upload-file"}
LOCALHOST = re.compile(r"(?:https?://)?(?:localhost|127\.0\.0\.1|\[::1\]|[\w-]+\.localhost)(?:[:/]|$)")
LOCAL_SERVERS = {"claude_browser", "claude_code_ios_simulator", "ccd_turn", "ccd_view", "visualize", "playwright"}
READS = {
    *("get", "list", "search", "read", "fetch", "query", "find", "view", "describe", "lookup", "show", "check"),
    *("guide", "status", "resolve"),
}
WRITES = {
    *("create", "update", "delete", "add", "edit", "send", "post", "write", "publish", "transition", "comment"),
    *("move", "set", "remove", "merge", "push", "upload", "archive", "execute", "run", "trigger", "reply", "assign"),
}
JIRA_WRITES = {"create", "update", "add", "edit", "comment", "transition", "assign"}


class Damaged:
    """A run whose state cannot be read is allowed nothing outside."""

    def __init__(self):
        self.contract = {"allowed": []}
        self.data = {"base": ""}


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


def git_problem(words, contract, base, root, folder):
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        if rest[0] == "-C" and len(rest) > 1:
            folder = folder / rest[1]
        rest = rest[2:] if rest[0] in GIT_VALUE else rest[1:]
    if not rest:
        return None
    name, options = rest[0], rest[1:]
    if name == "push":
        return push_problem(options, contract, base)
    if name == "send-email" or (name == "remote" and options and options[0] not in ("-v", "show", "get-url")):
        return f"A run does not change remotes or send mail. {ELSEWHERE}"
    if name == "update-ref" or (name == "branch" and {"-f", "--force", "-D", "-M", "-m", "-d"} & set(options)):
        return "Branches move only through `ship`."
    if name in GIT_CHANGES and folder.is_dir():
        top = state.git(folder, "rev-parse", "--show-toplevel", check=False)
        if top and Path(top).resolve() == root:
            return "This is the owner's checkout. Work in the item's worktree."
    return None


def gh_problem(words, contract):
    rest = [word for word in words[1:] if not word.startswith("-")]
    if words[1:2] == ["api"]:
        sends = {"-f", "-F", "--field", "--raw-field", "--input", "--method"}
        if any(word in sends or word.startswith(("-X", "--method=", "--input=")) for word in words):
            return f"The contract does not allow changes on GitHub. {ELSEWHERE}"
        return None
    if len(rest) < 2 or rest[0] == "search" or rest[1] in GH_READS:
        return None
    if rest[0] == "pr" and rest[1] in ("create", "edit", "ready") and "pull-request" in contract["allowed"]:
        return None
    return f"The contract does not allow `gh {rest[0]} {rest[1]}`. {ELSEWHERE}"


def curl_sends(words):
    method = re.search(r"(?:-X|--request)[= ]?(\w+)", " ".join(words))
    options = [word.split("=")[0] for word in words[1:] if word.startswith("-")]
    sends = any(option in CURL_SENDS or option[:2] in ("-d", "-F", "-T") for option in options)
    return sends or bool(method and method[1].upper() not in ("GET", "HEAD"))


def program_problem(words, contract, base, root, folder):
    name, rest = words[0], [word for word in words[1:] if not word.startswith("-")]
    outward = f"The contract does not allow `{' '.join([name, *rest[:1]])}`: it reaches outside. {ELSEWHERE}"
    if name == "git":
        return git_problem(words, contract, base, root, folder)
    if name in ("gh", "glab"):
        return gh_problem(words, contract)
    if name in ("jira", "acli"):
        return None if JIRA_READS & set(rest[:3]) or "jira-update" in contract["allowed"] else outward
    if name in OUTSIDE or ACTS.get(name, set()) & set(rest[:2]):
        return outward
    if name in RUNNERS and any(re.search(r"\b(deploy|publish|release)\b", word) for word in rest):
        return outward
    if name in ("curl", "wget") and curl_sends(words) and not any(LOCALHOST.match(word) for word in rest):
        return outward
    return None


def is_script(words, name):
    """Whether the words run this plugin's command with the given subcommand."""
    return any(Path(word).name == "autopilot.py" and after == name for word, after in zip(words, words[1:]))


def shell_problem(command, run, root, folder):
    for words in programs(command):
        if words[0] == "cd" and len(words) > 1:
            folder = folder / words[1]
        if problem := program_problem(words, run.contract, run.data["base"], root, folder):
            return problem
    private = re.compile(rf"{re.escape(state.FOLDER)}/(?:(?:run|contract)\.json|heartbeat)")
    if any(private.search(token) for token in tokens(command)):
        return "The run's state changes only through autopilot.py. Read it with `status`."
    return None


def file_problem(raw, root, folder):
    path = (folder / raw).resolve()
    if root in path.parents and root / state.FOLDER / "worktrees" not in path.parents:
        return "This file is in the owner's checkout. Change it in the item's worktree."
    return None


def connector_problem(tool, contract):
    server, _, name = tool[len("mcp__") :].partition("__")
    if server.casefold() in LOCAL_SERVERS:
        return None
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    words = set(re.split(r"[^a-z0-9]+", spaced.casefold()))
    writes = words & WRITES
    if words & READS and not writes:
        return None
    if "jira" in f"{server} {name}".casefold() and writes and writes <= JIRA_WRITES:
        if "jira-update" in contract["allowed"]:
            return None
        return f"The contract does not allow Jira updates. {ELSEWHERE}"
    return f"The contract does not allow {tool}: it may change something outside. {ELSEWHERE}"


def run_problem(payload, run, root):
    tool, inputs = payload.get("tool_name", ""), payload.get("tool_input") or {}
    folder = Path(payload.get("cwd") or root)
    if tool in ("Bash", "Monitor"):
        return shell_problem(str(inputs.get("command", "")), run, root, folder)
    if tool in ("Edit", "Write", "NotebookEdit"):
        return file_problem(str(inputs.get("file_path") or inputs.get("notebook_path") or ""), root, folder)
    if tool in ("AskUserQuestion", "EnterPlanMode", "ExitPlanMode"):
        return "Nobody is watching this run. Decide, `log` it, and use `for-you` for what only the owner can do."
    if tool in ("RemoteTrigger", "SendToProject", "SendToProjectContext"):
        return f"The contract does not allow messages or remote work. {ELSEWHERE}"
    if tool.startswith("mcp__"):
        return connector_problem(tool, run.contract)
    return None


def approval(payload, command):
    """Returns (decision, reason) for a command that would approve a contract."""
    words = tokens(command)
    if len(programs(command)) != 1 or not is_script(words, "approve") or {";", "&&", "||", "|", "&"} & set(words):
        return "deny", "Run `approve` on its own, so the owner sees exactly what they agree to."
    if payload.get("agent_id"):
        return "deny", "Only the main session can ask the owner to approve a contract."
    after = dict(zip(words, words[1:]))
    if after.get("--session") != payload.get("session_id"):
        return "deny", f"Use this session's id: --session {payload.get('session_id')}"
    run = Run(payload.get("cwd") or ".")
    digest = after.get("approve", "")
    if run.draft is None or len(digest) < 12 or not terms.digest(run.draft).startswith(digest):
        return "deny", "This is not the saved contract. Draft it again and use the number that prints."
    return "ask", f"Start this autopilot run? It works without asking you again.\n\n{terms.summary(run.draft)}"


def judge(payload):
    command = ""
    if payload.get("tool_name") in ("Bash", "Monitor"):
        command = str((payload.get("tool_input") or {}).get("command", ""))
    started = programs(command) if "autopilot.py" in command else []
    if any(is_script(words, "stop") for words in started):
        return "deny", "Only the owner stops a run, by typing `/autopilot:autopilot stop`."
    if any(is_script(words, "approve") for words in started):
        return approval(payload, command)
    root = own(payload)
    if root is None:
        return None
    try:
        run = Run(root)
        if not run.running:
            return None
    except state.Problem:
        run = Damaged()
    problem = run_problem(payload, run, root)
    return ("deny", problem) if problem else None


def main():
    try:
        found = judge(event())
    except state.Problem as problem:
        found = ("deny", str(problem))
    if found:
        decision, reason = found
        answer = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
        reply({"hookSpecificOutput": answer})
    return 0


if __name__ == "__main__":
    sys.exit(main())
