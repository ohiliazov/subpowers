"""Whether a run goes on. The one place that answers it, from recorded facts and never from what an agent says."""

from typing import NamedTuple

OPEN = ("todo", "doing")


class Answer(NamedTuple):
    stop: bool
    text: str  # why it stops, or what to do next


def closed(run):
    return sorted((item for item in run["items"] if item["status"] not in OPEN), key=lambda item: item["closed"])


def hours(run, now):
    return (now - run["started"] - run["paused"]) / 3600


def reason_to_stop(contract, run, now, intact):
    stop, source, done = contract["stop"], run["source"], closed(run)
    if run["status"] == "stopped":
        return run["stop_reason"]
    if run["stop_asked"] is not None:
        return f"You asked to stop: {run['stop_asked']}" if run["stop_asked"] else "You asked to stop"
    if not intact:
        return "The contract changed after you approved it"
    if source["state"] == "unreachable":
        return f"The source of work cannot be reached: {source['note']}"
    if stop["goal_check"] and run["goal_met"]:
        return f"The goal is met: `{stop['goal_check']}` passes"
    if stop["max_items"] and len(done) >= stop["max_items"]:
        return f"The limit of {stop['max_items']} items is reached"
    if stop["max_hours"] and hours(run, now) >= stop["max_hours"]:
        return f"The limit of {stop['max_hours']:g} hours is reached"
    patience = stop["no_progress_items"]
    if len(done) >= patience and all(item["status"] != "shipped" for item in done[-patience:]):
        return f"No progress: {patience} items in a row brought nothing"
    if source["state"] == "empty" and not any(item["status"] in OPEN for item in run["items"]):
        if any(item["status"] == "blocked" for item in done):
            return "Everything left waits for you"
        if stop["source_empty"]:
            return "There is no work left"
        if source["empty_looks"] >= patience:
            return f"No progress: looked for work {source['empty_looks']} times and found none"
    return None


def next_step(contract, run):
    if not run["baseline"]:
        return "Run `baseline`: it checks the starting point before any work."
    for status, step in (
        ("doing", "Finish item {id}, {title}: `ship`, `block` or `fail` it."),
        ("todo", "Run `next`: item {id}, {title}, is waiting."),
    ):
        for item in run["items"]:
            if item["status"] == status:
                return step.format(**item)
    source = contract["source"]
    place = source["kind"] + (f" ({source['location']})" if source["location"] else "")
    return f"Look for more work in {place}: `add` what serves the goal, or say `source empty`."


def decide(contract, run, now, intact=True):
    if reason := reason_to_stop(contract, run, now, intact):
        return Answer(True, reason)
    return Answer(False, next_step(contract, run))
