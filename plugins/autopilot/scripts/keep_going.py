#!/usr/bin/env python3
"""Stop: send the session back to work until the run's own stop conditions say it is over."""

import hashlib
import json
import sys

import state
from autopilot import Run
from events import event, own, reply

PATIENCE = 6  # times a session is sent back without recording anything


def resting(payload):
    """Whether something of the run still works in the background; its result wakes the session."""
    for task in payload.get("background_tasks") or []:
        if task.get("status") not in (None, "running", "pending"):
            continue
        if "agent" in str(task.get("type", "")).lower() or "autopilot.py" in str(task.get("command", "")):
            return True
    return False


def facts(data):
    known = {key: value for key, value in data.items() if key != "nudges"}
    return hashlib.sha256(json.dumps(known, sort_keys=True).encode()).hexdigest()


def reason_to_stop(answer, count):
    if answer.stop:
        return answer.text
    if count > PATIENCE:
        return f"No progress: the session was sent back to work {PATIENCE} times and recorded nothing"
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
