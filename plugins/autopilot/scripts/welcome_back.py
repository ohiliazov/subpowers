#!/usr/bin/env python3
"""SessionStart: name a run that this session holds, or that was interrupted here."""

import sys

import autopilot
import state
from events import context, event, nearby, own, reply


def message(run, session):
    if run.data["session"] == session:
        return (
            f"This session holds an autopilot run in {run.root}. Load the skill autopilot:autopilot and go on.\n\n"
            f"{autopilot.status(run, None)}"
        )
    if state.alive(run.folder):
        return (
            f"An autopilot run is working in {run.root} in another session. Do not start or resume one here, and leave "
            f"its worktrees in {state.FOLDER}/worktrees alone."
        )
    return (
        f"An autopilot run in {run.root} was interrupted. Its goal: {run.contract['goal']}. Tell the owner in one line, "
        "and resume it with the skill autopilot:autopilot only if they say so."
    )


def main():
    payload = event()
    root = own(payload) or nearby(payload)
    if root is None:
        return 0
    try:
        run = autopilot.Run(root)
        if run.running:
            context("SessionStart", message(run, payload.get("session_id")))
    except state.Problem as problem:
        reply({"systemMessage": f"autopilot: {problem}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
