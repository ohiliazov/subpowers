#!/usr/bin/env python3
"""SessionEnd: a run whose session ends can be resumed at once by the next one."""

import sys

import state
from autopilot import Run
from events import event, own, reply


def main():
    payload = event()
    root = own(payload)
    if root is None:
        return 0
    try:
        run = Run(root)
        with state.locked(run.folder):
            run.load()
            if run.running and run.data["session"] == payload["session_id"]:
                run.release()
    except state.Problem as problem:
        reply({"systemMessage": f"autopilot: {problem}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
