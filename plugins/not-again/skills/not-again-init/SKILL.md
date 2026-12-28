---
name: not-again-init
description: >
  Prepares a project for Not Again checkups: makes the private report folder that git ignores, checks Python, and
  shows which past Claude Code and Codex sessions can be read. Use when the user asks to set up or initialize Not
  Again, or its reports show up in git. Not for: the checkup itself, which is the not-again skill.
---

# Not Again: setup

Goal: the first checkup can start, and its reports about private work cannot end up in git by accident.

Script paths are relative to this skill's folder. Run them from the project folder. They need Python 3.9+ and nothing else.

1. Prepare the folder. It changes nothing outside `not-again/` and is safe to run again:

   ```bash
   python3 ../not-again/scripts/init.py --project .
   ```

   If it stops because git already tracks reports, show the files and ask before untracking them. Say that earlier
   commits still hold them.
2. See what can be read:

   ```bash
   python3 ../not-again/scripts/transcripts.py list --project .
   ```

3. Reply with the folder, the number of sessions per client and their dates. With no sessions, say that a checkup needs
   past sessions on this computer. With some, offer a first checkup. Do not start one unasked.
