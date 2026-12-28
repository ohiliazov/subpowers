#!/usr/bin/env python3
"""Stop: send the session back to work until the run's own stop conditions say it is over."""

import hashlib
import json
import re
import sys

import state
from autopilot import Run
from events import event, own, reply

PATIENCE = 6  # times a session is sent back without the work getting any further
# Commands that serve or follow something and never finish, so waiting for them would never end.
ENDLESS = re.compile(
    r"\b(dev|serve|server|start|watch|runserver|uvicorn|gunicorn|vite|storybook|preview|nodemon)\b"
    r"|--watch|http\.server|\btail\s+-\w*[fF]|\bcompose\b.*\bup\b"
)


def resting(payload):
    """Whether something of the run still works in the background; its result wakes the session."""
    for task in payload.get("background_tasks") or []:
        if task.get("status") not in (None, "running", "pending"):
            continue
        command = str(task.get("command", ""))
        if "agent" in str(task.get("type", "")).lower() or "autopilot.py" in command:
            return True
        if command and not ENDLESS.search(command):
            return True
    return False


def facts(data):
    """What counts as getting further. Notes and decisions do not: writing them could go on for ever."""
    items = [[item[key] for key in ("id", "status", "verified", "tries")] for item in data["items"]]
    known = {"items": items, "baseline": data["baseline"], "source": data["source"]["empty_looks"]}
    return hashlib.sha256(json.dumps(known, sort_keys=True).encode()).hexdigest()


def reason_to_stop(answer, count):
    if answer.stop:
        return answer.text
    if count > PATIENCE:
        return f"No progress: the session was sent back to work {PATIENCE} times and no item got further"
    return None


def what_now(run):
    """What the session is told instead of ending its turn."""
    if run.running:
        answer, now, nudges = run.answer(), facts(run.data), run.data["nudges"]
        count = nudges["count"] + 1 if nudges["facts"] == now else 1
        reason = reason_to_stop(answer, count)
        if reason is None:
            run.data["nudges"] = {"facts": now, "count": count}
            run.save()
            state.beat(run.folder)
            return f"The autopilot run is not over. Continue: {answer.text}"
        run.finish(reason)
    run.data["announced"] = True
    run.save()
    return (
        f"The autopilot run is over: {run.data['stop_reason']}. Read its report, {run.data['report']}, and tell the "
        "owner in a few lines what shipped, what waits for them and why it stopped. Start no more work."
    )


def main():
    payload = event()
    root = own(payload)
    if root is None or payload.get("agent_id"):
        return 0
    try:
        run = Run(root)
        if run.data is None or run.data["session"] != payload["session_id"] or run.data["announced"]:
            if resting(payload):
                return 0  # its agents stay under the run's rules until they are done
            state.forget(payload["session_id"])
            return 0
        if run.running and resting(payload):
            state.beat(run.folder)
            return 0
        with state.locked(run.folder):
            run.load()
            reply({"decision": "block", "reason": what_now(run)})
    except state.Problem as problem:
        reply({"systemMessage": f"autopilot cannot go on: {problem}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
