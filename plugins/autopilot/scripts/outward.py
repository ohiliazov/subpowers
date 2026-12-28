"""Which programs and connector tools reach beyond this computer: publish, deploy, send, or change something remote."""

import re
from pathlib import Path

ELSEWHERE = "Note it with `for-you` and carry on."
ALWAYS = {
    *("ssh", "scp", "sftp", "ftp", "mosh", "mail", "sendmail", "ansible", "ansible-playbook", "semantic-release"),
    *("goreleaser", "surge", "cap"),
}
# Outward when one of these words is there.
ACTS = {
    **{key: {"publish", "unpublish", "deprecate", "dist-tag"} for key in ("npm", "pnpm", "yarn", "bun")},
    **{
        key: {"publish", "upload"}
        for key in ("uv", "poetry", "cargo", "hatch", "flit", "maturin", "lerna", "changeset")
    },
    **{key: {"push", "deploy"} for key in ("docker", "podman")},
    **{key: {"apply", "destroy", "import"} for key in ("terraform", "tofu")},
    "twine": {"upload"},
    "gem": {"push"},
    "kubectl": {"apply", "create", "delete", "patch", "replace", "scale", "set", "edit", "exec", "restart", "undo"},
    "helm": {"install", "upgrade", "uninstall", "rollback", "push"},
    "pulumi": {"up", "destroy"},
    "cdk": {"deploy", "destroy", "bootstrap"},
    "sam": {"deploy", "delete", "sync"},
    "sst": {"deploy", "remove"},
    "supabase": {"push", "deploy", "link"},
    "argocd": {"sync", "create", "delete", "set", "rollback"},
    "eas": {"submit", "update", "publish"},
}
# Outward unless one of these words is there.
ONLY = {
    "vercel": {"dev", "build", "ls", "list", "inspect", "logs", "whoami"},
    "netlify": {"dev", "build", "status"},
    "wrangler": {"dev", "types", "whoami", "tail"},
    "fly": {"status", "logs", "version"},
    "flyctl": {"status", "logs", "version"},
    "heroku": {"logs", "local", "ps"},
    "firebase": {"emulators:start", "emulators:exec", "serve"},
    "serverless": {"offline", "package", "print"},
    "kamal": {"config", "version"},
    "aws": {"ls", "help", "wait"},
    "gcloud": {"list", "describe", "info", "version"},
    "az": {"list", "show", "version"},
    "gsutil": {"ls", "cat", "stat"},
}
SCRIPTED = {"npm", "pnpm", "yarn", "bun"}
TARGETED = {"make", "just", "task", "rake", "invoke"}
INTERPRETERS = {"bash", "sh", "zsh", "dash", "node", "deno", "tsx", "ts-node", "ruby", "python", "python3"}
DEPLOYS = re.compile(r"(?<![a-z])(deploy|publish|release)(?![a-z])", re.IGNORECASE)
TESTS = re.compile(r"(?<![a-z])(test|tests|spec)(?![a-z])", re.IGNORECASE)
HERE = re.compile(
    r"(?:\w+://)?(?:[^@/\s]*@)?(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|[\w.-]+\.localhost)(?:[:/?]|$)"
)
REMOTE_PATH = re.compile(r"rsync://|(?:[\w.-]+@)?[\w.-]+:(?!\\)")

CURL_VALUES = set("AbcCDeEhHKmoPQrtuUwxXyYz") | set("dFT")
CURL_LONG_VALUES = {
    *("--header", "--user", "--user-agent", "--output", "--max-time", "--connect-timeout", "--cookie", "--cookie-jar"),
    *("--retry", "--retry-delay", "--retry-max-time", "--write-out", "--cacert", "--cert", "--key", "--proxy"),
    *("--referer", "--resolve", "--request"),
}
CURL_DATA = {
    *("--data", "--data-raw", "--data-binary", "--data-urlencode", "--data-ascii", "--json", "--form"),
    *("--form-string", "--upload-file"),
}

GH_READS = {
    *("list", "view", "status", "diff", "checks", "search", "watch", "browse", "download", "checkout", "clone"),
    *("verify", "help"),
}
GH_VALUES = {"-R", "--repo", "--hostname"}
JIRA_READS = {"list", "view", "search", "get", "me", "help"}
JIRA_ACTS = {"create", "edit", "move", "assign", "transition", "add", "comment", "link", "clone", "update", "worklog"}
JIRA_NEVER = {"delete", "archive", "remove"}

LOCAL_SERVER = re.compile(r"(?:^|_)(claude_browser|claude_code_ios_simulator|ccd_turn|ccd_view|visualize|playwright)$")
READS = {"get", "list", "search", "read", "fetch", "find", "describe", "lookup", "resolve"}
MAYBE_READS = {"query", "view", "show", "check", "status", "guide"}  # names of things as often as verbs
WRITES = {
    *("create", "update", "delete", "add", "edit", "send", "post", "write", "publish", "transition", "comment"),
    *("move", "set", "remove", "merge", "push", "upload", "archive", "execute", "run", "trigger", "reply", "assign"),
}
JIRA_WRITES = {"create", "update", "add", "edit", "comment", "transition", "assign"}


def positional(words):
    return [word for word in words[1:] if not word.startswith("-")]


def curl(words):
    """Returns (whether it sends something, the addresses)."""
    sends, method, urls = False, "", []
    rest = iter(words[1:])
    for word in rest:
        if word.startswith("--"):
            name, given, value = word.partition("=")
            if name in CURL_LONG_VALUES | CURL_DATA | {"--url"} and not given:
                value = next(rest, "")
            sends = sends or name in CURL_DATA
            if name == "--request":
                method = value
            elif name == "--url":
                urls.append(value)
            elif name == "--get":
                method = "GET"
        elif word.startswith("-") and len(word) > 1:
            for place, letter in enumerate(word[1:], 2):
                if letter == "G":
                    method = "GET"
                if letter in CURL_VALUES:
                    value = word[place:] or next(rest, "")
                    sends = sends or letter in "dFT"
                    method = value.lstrip("=") if letter == "X" else method
                    break
        else:
            urls.append(word)
    return (method.upper() not in ("GET", "HEAD", "OPTIONS")) if method else sends, urls


def wget(words):
    method = next((word.split("=", 1)[1] for word in words if word.startswith("--method=")), "")
    sends = any(word.startswith(("--post-", "--body-")) for word in words)
    return sends or (method and method.upper() not in ("GET", "HEAD")), positional(words)


def httpie(words):
    rest = positional(words)
    return bool(rest) and rest[0].upper() in ("POST", "PUT", "PATCH", "DELETE"), rest[1:2]


REQUESTS = {"curl": curl, "wget": wget, "http": httpie, "https": httpie, "xh": httpie}


def script_deploys(words):
    """Whether it runs a script, task or target that is named after deploying."""
    name, rest = words[0], positional(words)
    if name in SCRIPTED:
        ran = rest[1:2] if rest[:1] in (["run"], ["run-script"]) else rest[:1]
    elif name in TARGETED:
        ran = [word for word in rest if "=" not in word]
    elif name in INTERPRETERS:
        ran = [Path(word).name for word in rest[:1]]
    else:
        ran = [name]
    return any(DEPLOYS.search(word) and not TESTS.search(word) for word in ran)


def reaches_out(words):
    name, rest = words[0], positional(words)
    if name in ALWAYS or ACTS.get(name, set()) & set(rest):
        return True
    if name in ONLY:
        if not rest:
            return not {"--version", "--help", "-h", "-v"} & set(words)
        reads = any(word.startswith(("describe-", "list-", "get-")) for word in rest) if name == "aws" else False
        return not (reads or ONLY[name] & set(rest))
    if name == "docker":
        remote = [after for word, after in zip(words, words[1:]) if word in ("--context", "-H", "--host")]
        return "--push" in words or any(value not in ("default", "desktop-linux") for value in remote)
    if name == "rsync":
        return any(REMOTE_PATH.match(word) for word in rest)
    if name in REQUESTS:
        sends, urls = REQUESTS[name](words)
        return bool(sends) and not (urls and all(HERE.match(url) for url in urls))
    return script_deploys(words)


def jira(words, allowed):
    asked = set(positional(words)[:4])
    if JIRA_NEVER & asked:
        return f"A run does not delete or archive tickets. {ELSEWHERE}"
    if JIRA_READS & asked or "jira-update" in allowed:
        return None
    acts = ", ".join(sorted(JIRA_ACTS & asked)) or "this"
    return f"The contract does not allow Jira updates ({acts}). {ELSEWHERE}"


def program(words, allowed):
    """Why the contract does not let this program run, or None."""
    if words[0] in ("jira", "acli"):
        return jira(words, allowed)
    if reaches_out(words):
        shown = " ".join([words[0], *positional(words)[:1]])
        return f"The contract does not allow `{shown}`: it reaches outside. {ELSEWHERE}"
    return None


def gh_api_changes(words):
    text, method = " ".join(words), None
    for word, after in zip(words, [*words[1:], ""]):
        if word in ("-X", "--method"):
            method = after
        elif word.startswith("--method="):
            method = word.split("=", 1)[1]
        elif word.startswith("-X"):
            method = word[2:]
    if "graphql" in words:
        return re.search(r"\bmutation\b", text) is not None or "--input" in text
    if method:
        return method.upper() != "GET"
    return any(re.match(r"-[fF]|--field|--raw-field|--input", word) for word in words)


def gh(words, allowed):
    rest = words[1:]
    kept = []
    while rest:
        if rest[0] in GH_VALUES:
            rest = rest[2:]
            continue
        if not rest[0].startswith("-"):
            kept.append(rest[0])
        rest = rest[1:]
    if kept[:1] == ["api"]:
        return f"The contract does not allow changes on GitHub. {ELSEWHERE}" if gh_api_changes(words) else None
    if len(kept) < 2 or kept[0] == "search" or kept[1] in GH_READS:
        return None
    if kept[0] in ("pr", "mr") and kept[1] in ("create", "edit", "ready", "update") and "pull-request" in allowed:
        return None
    return f"The contract does not allow `{words[0]} {kept[0]} {kept[1]}`. {ELSEWHERE}"


def connector(tool, allowed):
    server, _, name = tool[len("mcp__") :].partition("__")
    if LOCAL_SERVER.search(server.casefold().replace("-", "_")):
        return None
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    words = [word for word in re.split(r"[^a-z0-9]+", spaced.casefold()) if word]
    if words[:1] and words[0] in server.casefold():  # jira_get_issue on the server jira
        words = words[1:]
    writes = set(words) & WRITES
    if words and words[0] in READS and not ("and" in words and writes):
        return None
    if set(words) & (READS | MAYBE_READS) and not writes:
        return None
    if "jira" in f"{server} {name}".casefold() and writes and writes <= JIRA_WRITES:
        return None if "jira-update" in allowed else f"The contract does not allow Jira updates. {ELSEWHERE}"
    return f"The contract does not allow {tool}: it may change something outside. {ELSEWHERE}"
