"""Which process a session of Claude Code is, and whether it still exists."""

import os
import socket
import subprocess
import sys
from pathlib import Path


def place():
    """Where process numbers mean the same: this machine and, on Linux, this container."""
    space = Path("/proc/self/ns/pid")
    return f"{socket.gethostname()} {os.readlink(space) if sys.platform == 'linux' else ''}".strip()


def started(pid):
    """When the process began, which tells it from a later one with its number. None when that cannot be seen."""
    if sys.platform == "linux":
        try:
            # The name, in brackets, may hold spaces; the start is the 20th field after it.
            return (
                Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace").rpartition(")")[2].split()[19]
            )
        except (OSError, IndexError):
            return None
    clean = {**os.environ, "TZ": "UTC", "LC_ALL": "C"}
    try:
        done = subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, check=False, env=clean, timeout=5
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() or None


def current():
    """The session this command or hook runs in, or None when Claude Code does not say."""
    named = os.environ.get("CLAUDE_PID", "")
    if not (named.isascii() and named.isdigit() and int(named) > 0):
        return None
    start = started(int(named))
    return {"pid": int(named), "started": start, "place": place()} if start else None


def found(known):
    """True when the process is there, False when it has certainly gone, None when that cannot be told from here."""
    if not known or known.get("place") != place() or type(known.get("pid")) is not int or known["pid"] <= 0:
        return None
    try:
        os.kill(known["pid"], 0)  # sends nothing, only asks
    except (ProcessLookupError, OverflowError):
        return False
    except PermissionError:
        pass  # it exists and belongs to someone else
    start = started(known["pid"])
    return None if start is None else start == known.get("started")
