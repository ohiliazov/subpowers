#!/usr/bin/env python3
"""UserPromptSubmit: the owner's own `/autopilot:autopilot stop` ends the run, whatever the agent thinks."""

import argparse
import re
import sys

import autopilot
import state
from events import context, event, nearby, own, reply

STOP = re.compile(r"\s*/autopilot(?::autopilot)?\s+stop\b[\s:,.]*(.*)", re.DOTALL)


def main():
    payload = event()
    said = STOP.fullmatch(str(payload.get("prompt", "")))
    root = said and (own(payload) or nearby(payload))
    if not root:
        return 0
    try:
        run = autopilot.Run(root)
        with state.locked(run.folder):
            run.load()
            if not run.running:
                return 0
            text = autopilot.stop(run, argparse.Namespace(reason=said[1]))
            run.data["announced"] = True
            run.save()
            state.forget(run.data["session"])
    except state.Problem as problem:
        reply({"systemMessage": f"autopilot could not stop the run: {problem}"})
        return 0
    context("UserPromptSubmit", f"{text}\nTell the owner in a few lines what the report says. Start no more work.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
