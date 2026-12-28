"""The contract between the owner and a run: what is wanted, what is allowed, and when to stop."""

import hashlib
import json
import math

JOBS = ("implement", "fix", "design", "plan", "research", "full-auto")
# The owner's own lists. Their place is fixed, so a contract cannot name another one.
OWN = {"backlog": ".subpowers/backlog.md", "active": ".subpowers/active.md"}
SOURCES = (*OWN, "jira", "file", "issues", "plans", "findings")
PERMISSIONS = {
    "push": "push the default branch",
    "pull-request": "open and edit pull requests",
    "jira-update": "update Jira tickets",
}
STOP = {
    "goal_check": None,
    "source_empty": True,
    "max_items": None,
    "max_hours": None,
    "no_progress_items": 3,
    "blocked_on_owner": True,
}
FIELDS = ("goal", "job", "source", "checks", "allowed", "stop", "base")


class Invalid(ValueError):
    pass


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def is_hours(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def unknown(data, known, prefix=""):
    return [f"unknown field {prefix}{key}" for key in data if key not in known]


def source_problems(source):
    if not isinstance(source, dict):
        return ["source must have a kind and a location"]
    found = unknown(source, ("kind", "location"), "source.")
    if source.get("kind") not in SOURCES:
        found.append(f"source.kind must be one of: {', '.join(SOURCES)}")
    elif source["kind"] in OWN:
        if source.get("location") not in (None, "", OWN[source["kind"]]):
            found.append(f"source.location of {source['kind']} is always {OWN[source['kind']]}: leave it out")
    elif source["kind"] != "findings" and not is_text(source.get("location")):
        found.append("source.location is missing")
    elif not isinstance(source.get("location", ""), str):
        found.append("source.location must be text")
    return found


def stop_problems(stop):
    if not isinstance(stop, dict):
        return ["stop must be a set of conditions"]
    found = unknown(stop, STOP, "stop.")
    full = {**STOP, **stop}
    if full["goal_check"] is not None and not is_text(full["goal_check"]):
        found.append("stop.goal_check must be a command or null")
    if not isinstance(full["source_empty"], bool):
        found.append("stop.source_empty must be true or false")
    if full["max_items"] is not None and not is_count(full["max_items"]):
        found.append("stop.max_items must be a whole number above 0, or null")
    if full["max_hours"] is not None and not is_hours(full["max_hours"]):
        found.append("stop.max_hours must be a number above 0, or null")
    if not is_count(full["no_progress_items"]):
        found.append("stop.no_progress_items must be a whole number above 0: it cannot be turned off")
    if full["blocked_on_owner"] is not True:
        found.append("stop.blocked_on_owner cannot be turned off")
    return found


def problems(data):
    if not isinstance(data, dict):
        return ["the contract must be a JSON object"]
    found = unknown(data, FIELDS)
    if not is_text(data.get("goal")):
        found.append("goal is missing")
    if data.get("job") not in JOBS:
        found.append(f"job must be one of: {', '.join(JOBS)}")
    found += source_problems(data.get("source"))
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks or not all(is_text(check) for check in checks):
        found.append("checks needs at least one command")
    if not isinstance(data.get("base", ""), str):
        found.append("base must be the name of a branch")
    allowed = data.get("allowed", [])
    if not isinstance(allowed, list):
        found.append("allowed must be a list")
    else:
        found += [
            f"allowed cannot hold {name!r}, only: {', '.join(PERMISSIONS)}"
            for name in allowed
            if name not in tuple(PERMISSIONS)
        ]
    return found + stop_problems(data.get("stop", {}))


def complete(data):
    """The draft with every default written out. Raises Invalid with all problems at once."""
    if found := problems(data):
        raise Invalid("\n".join(found))
    source = data["source"]
    return {
        "goal": data["goal"].strip(),
        "job": data["job"],
        "source": {
            "kind": source["kind"],
            "location": OWN.get(source["kind"]) or source.get("location", "").strip(),
        },
        "checks": list(data["checks"]),
        "allowed": sorted(set(data.get("allowed", []))),
        "stop": {**STOP, **data.get("stop", {})},
        "base": data.get("base", "").strip(),
    }


def digest(contract):
    text = json.dumps(contract, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stops(stop):
    found = []
    if stop["goal_check"]:
        found.append(f"`{stop['goal_check']}` passes")
    if stop["source_empty"]:
        found.append("no work is left in the source")
    if stop["max_items"]:
        found.append(f"{stop['max_items']} items are closed")
    if stop["max_hours"]:
        found.append(f"{stop['max_hours']:g} hours of work have passed")
    found.append(f"{stop['no_progress_items']} items in a row bring nothing")
    found.append("everything left waits for you")
    return found


def summary(contract):
    """What the owner agrees to, one line each: a permission prompt folds what is longer than ten lines."""
    source = contract["source"]
    allowed = [PERMISSIONS[name] for name in contract["allowed"]]
    place = source["kind"] + (f" ({source['location']})" if source["location"] else "")
    lines = [
        f"Goal: {contract['goal']}",
        f"Job: {contract['job']}, with work from: {place}",
        "May also: " + ("; ".join(allowed) if allowed else "nothing leaves this computer"),
        f"Stops when: {'; or '.join(stops(contract['stop']))}",
        f"Finished work goes to: the local branch `{contract['base']}`",
        "Checks before anything lands: " + "; ".join(f"`{check}`" for check in contract["checks"]),
    ]
    return "\n".join(lines)
