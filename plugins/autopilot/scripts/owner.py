#!/usr/bin/env python3
"""UserPromptSubmit: the owner's own `/autopilot:autopilot stop` ends the run, whatever the agent thinks."""

import argparse
import re
import sys

import autopilot
import state
from events import context, event, nearby, own, reply

STOP = re.compile(r"\s*/autopilot(?::autopilot)?\s+stop\s*(?:[.!]*|[:,]\s*(.*))\s*", re.DOTALL)
PERHAPS = re.compile(r"\s*/autopilot(?::autopilot)?\s+stop\s")

UNCLEAR = (
    "An autopilot run is going on, and this did not stop it. Tell the owner: to stop it, type "
    "`/autopilot:autopilot stop`, with a reason after a colon if they like."
)


def main():
    payload = event()
    prompt = str(payload.get("prompt", ""))
    said = STOP.fullmatch(prompt)
    root = (said or PERHAPS.match(prompt)) and (own(payload) or nearby(payload))
    if not root:
        return 0
    try:
        run = autopilot.Run(root)
        with state.locked(run.folder):
            run.load()
            if not run.running:
                return 0
            if not said:
                context("UserPromptSubmit", UNCLEAR)
                return 0
            text = autopilot.stop(run, argparse.Namespace(reason=said[1] or ""))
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
