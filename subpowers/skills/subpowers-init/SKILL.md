---
name: subpowers-init
description: >
  Use once per repository to set up subpowers, or again to repair its setup:
  records the pilot, writes the project contract from commands that were
  really run, and shows which hooks are on. Not for: changing what a skill
  does, or running the checks before "done" (`subpowers-check`). Trigger on:
  "set up subpowers", "initialize subpowers", "create the contract",
  "/subpowers-init".
---

# Init

<directives>
Goal: a repository where every subpowers skill and hook works from verified commands. Not a contract full of guesses, and never one that replaces what the owner already wrote.
</directives>

## Steps

1. **Look first.** Find the repository root, and read `.claude/subpowers.md`, `docs/subpowers/profile.md` and
   `.gitignore` if they exist. Everything already there stays; this skill only adds what is missing and fixes a command
   that no longer runs. Outside a git repository, say so and stop: the hooks need one.
2. **Pilot.** Without a pilot line in `docs/subpowers/profile.md`, ask for a name, handle or email. Add the file to
   `.gitignore` before writing it, in the format the profile hook gives.
3. **Find the commands** in the package manifest, `Makefile` or `justfile`, CI workflow and README. Prefer the project's
   own entry point to a raw command.
4. **Run each one** and read its result. Run only checks: never a command that deploys, publishes, migrates, deletes or
   installs. A command that fails because the project is red is still right, so note it; one that does not
   exist is left out.
5. **Show the contract, then write it.** Build `.claude/subpowers.md` from `../../templates/subpowers.md`, resolved from
   this skill's directory: only the sections that apply, no placeholders left. Point `## Project rules`, references
   included, at the files where the rules already live. Name what `## Gates` will run at each turn's end and that
   `## Review` costs one model call per changed turn; both are the owner's choice. Write it after the user's yes.
6. **Prove it.** Run every gate once from the repository root, and check with `git check-ignore` that the profile is
   ignored.

## Done when

- Every command in the contract ran in this session, with its result reported.
- The profile exists and git ignores it; nothing the owner wrote was lost.
- The reply names the files written, the hooks that are on, and any command that is red.
- Nothing is committed unless the user asked.
