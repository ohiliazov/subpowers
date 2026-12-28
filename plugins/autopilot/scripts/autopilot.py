#!/usr/bin/env python3
"""Run a goal to its stop condition, one verified item at a time. Never pushes.

Every change to a run goes through here: the contract, the items, their worktrees, checks, landing and the end.
Python 3.9+ and git, standard library only, on macOS or Linux.
"""

import argparse
import contextlib
import json
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

import contract as terms
import lists
import state
import work
from decide import OPEN, decide
from state import Problem

FINISHING = ("implement", "fix", "full-auto")  # jobs after which a feature is done; others only prepare it
PLANNING = ("plan", "research")
TRIES = 8  # times an item's checks may fail before it has to be given up
KEYS = (
    "id",
    "status",
    "session",
    "terms",
    "base",
    "started",
    "paused",
    "source",
    "items",
    "decisions",
    "needs",
    "nudges",
)


class Run:
    """The state of one project, changed only while its lock is held."""

    def __init__(self, start="."):
        self.root = state.main_checkout(Path(start).resolve())
        self.folder = self.root / state.FOLDER
        self.draft = self.contract = self.data = None
        self.load()

    def load(self):
        self.draft = state.read(self.folder / "contract.json")
        self.data = state.read(self.folder / "run.json")
        if self.data is not None and (missing := [key for key in KEYS if key not in self.data]):
            raise Problem(f"{self.folder / 'run.json'} is incomplete, it has no {', '.join(missing)}")
        self.contract = self.data["terms"] if self.data else None

    @property
    def running(self):
        return self.data is not None and self.data["status"] == "running"

    @property
    def alive(self):
        """Whether a session is working on it now."""
        return self.data["released"] is None and state.alive(self.folder)

    def release(self):
        """The session ended: another one may resume the run at once."""
        self.data["released"] = time.time()
        self.save()

    def take_back(self):
        """A session works on it from now on. The time nobody did is no working time."""
        now = time.time()
        if not self.alive:
            self.data["paused"] += now - (state.last_beat(self.folder) or now)
        self.data["released"] = None
        state.beat(self.folder)
        self.save()

    def elsewhere(self):
        """Why this session cannot have a run that is alive, and what can be done about it."""
        there = f"`claude --resume {self.data['session']}`"
        if state.seen(self.folder):
            return f"The run is still running in another session. Go on there ({there}), or close that session to resume it here"
        quiet = int((time.time() - state.last_beat(self.folder)) // 60)
        return (
            f"The run may still be running in another session: it last worked {quiet} minutes ago, and it cannot be told "
            f"from here whether that session still exists. Go on there ({there}), or resume it here in {state.STALE // 60 - quiet} minutes"
        )

    def follow_owner(self):
        """Take in that the owner removed commits, before any work is built on them or landed again."""
        if aside := work.set_aside(self.root, self.data["base"]):
            self.data["needs"].append(
                f"You removed commits from `{self.data['base']}`, so they were not landed again. They are on `{aside}`: "
                "delete it, or merge what you still want."
            )
            self.save()

    def need(self):
        if not self.running:
            raise Problem("There is no run going on in this project")

    def save(self):
        state.write(self.folder / "run.json", self.data)
        for name, title, key in (("decisions.md", "Decisions", "decisions"), ("for-you.md", "For you", "needs")):
            lines = [f"- {line}" for line in self.data[key]]
            state.write_text(self.folder / name, "\n".join([f"# {title}", "", *(lines or ["Nothing yet."])]) + "\n")

    def item(self, number, *statuses):
        for item in self.data["items"]:
            if item["id"] == number:
                if item["status"] not in statuses:
                    raise Problem(f"Item {number} is {item['status']}, not {' or '.join(statuses)}")
                return item
        raise Problem(f"There is no item {number}")

    def answer(self):
        return decide(self.contract, self.data, time.time(), intact=self.draft == self.contract)

    def add(self, title, ref="", first=False):
        numbers = [int(item["id"]) for item in self.data["items"]]
        item = {
            "id": str(max(numbers, default=0) + 1),
            "title": title,
            "ref": ref,
            "status": "todo",
            "commit": None,
            "verified": None,
            "goal_met": False,
            "shipping": None,
            "tries": 0,
            "checks": "",
            "evidence": "",
            "note": "",
            "branch": "",
            "worktree": "",
            "closed": None,
        }
        self.data["items"].insert(0 if first else len(numbers), item)
        self.data["source"].update(state="open", empty_looks=0)
        return item

    def close(self, item, status, note):
        item.update(status=status, closed=time.time(), note=note)
        if item["worktree"]:
            kept = work.close_work(self.root, Path(item["worktree"]), item["branch"])
            item.update(note=f"{note} ({kept.text})", worktree="")

    @property
    def own_list(self):
        """Which of the owner's lists the work comes from, or None."""
        kind = self.contract["source"]["kind"]
        return kind if kind in terms.OWN else None

    @property
    def finished_plan(self):
        return self.folder / "reports" / f"{self.data['id']}-plan.md"

    def settle(self):
        """Take what shipped off the owner's list, once every part of an entry has."""
        if self.own_list is None:
            return
        left = [item for item in self.data["items"] if item["ref"] and not item.get("settled")]
        for ref in dict.fromkeys(item["ref"] for item in left):
            parts = [item for item in left if item["ref"] == ref]
            if any(item["status"] != "shipped" for item in parts):
                continue
            for item in parts:
                item["settled"] = True
            if self.contract["job"] not in FINISHING:
                continue
            with self.told(f"Taking “{ref}” off {terms.OWN[self.own_list]}"):
                if self.own_list == "backlog":
                    lists.remove(self.root, ref, self.folder / "reports" / f"{self.data['id']}-plans")
                elif lists.tick(self.root, ref):
                    lists.finish_plan(self.root, self.finished_plan)

    @contextlib.contextmanager
    def told(self, doing):
        """A run has to be able to end, so what goes wrong while it does is put before the owner."""
        try:
            yield
        except Problem as problem:
            self.data["needs"].append(f"{doing} did not work: {line(str(problem))}")

    def finish(self, reason):
        """End the run: keep unfinished work on its branches, land what can land, write the report."""
        for item in self.data["items"]:
            with self.told(f"Closing {item['title']}"):
                if item["worktree"]:
                    kept = work.close_work(self.root, Path(item["worktree"]), item["branch"])
                    item["worktree"] = ""
                    if item["status"] != "shipped":
                        item.update(status="todo", note=kept.text)
                elif item["status"] == "shipped" and item["branch"]:
                    work.drop(self.root, item["branch"])
        with self.told("Landing the verified work"):
            work.clear_checks(self.root)
            if work.exists(self.root, work.LINE):
                self.follow_owner()
                work.land(self.root, self.data["base"])
        self.settle()
        path = self.folder / "reports" / f"{self.data['id']}.md"
        self.data.update(status="stopped", stop_reason=reason, ended=time.time(), report=str(path))
        state.write_text(path, report(self))
        self.save()
        return path


def line(text):
    return " ".join(text.split())


def text_of(value, name):
    if not value or not value.strip():
        raise Problem(f"{name} is missing: say it in one line")
    return line(value)


def report(run):
    data = run.data
    groups = {name: [i for i in data["items"] if i["status"] == name] for name in ("shipped", "blocked", "failed")}
    unfinished = [item for item in data["items"] if item["status"] in OPEN]

    def entry(item):
        name = f"**{item['title']}**" + (f" ({item['ref']})" if item["ref"] else "")
        if item["status"] == "shipped":
            if item.get("plan"):
                return f"- {name}: {item['evidence']} Plan: `{item['plan']}`."
            return f"- {name}: {item['evidence']} Commit `{item['commit'][:10]}`, checks passed on it."
        return f"- {name}" + (f": {item['note']}" if item["note"] else ": not started")

    def part(title, lines):
        return [f"## {title}", "", *(lines or ["Nothing."]), ""]

    there = work.exists(run.root, data["base"])
    waiting = work.waiting(run.root, data["base"]) if there else 0
    where = (
        f"{waiting} verified commits are not on `{data['base']}` yet. When your checkout is clean, run "
        f"`git merge --ff-only {work.LINE}` there. If `{data['base']}` has new commits of its own, use "
        f"`git merge {work.LINE}`."
        if waiting
        else f"Everything shipped is on your local `{data['base']}`."
        if there
        else f"Your branch `{data['base']}` is gone. The verified work is on `{work.LINE}`."
    )
    result = (
        f"**Result:** {len(groups['shipped'])} shipped, {len(groups['blocked'])} waiting for you, "
        f"{len(groups['failed'])} given up, {len(unfinished)} not finished. {where}"
    )
    lines = [
        f"# Autopilot: {line(run.contract['goal'])}",
        "",
        f"**Why it stopped:** {data['stop_reason']}",
        "",
        result,
        "",
        *(
            [f"**The plan is finished.** It was moved to `{run.finished_plan}`.", ""]
            if run.finished_plan.exists()
            else []
        ),
        *part("Shipped", [entry(item) for item in groups["shipped"]]),
        *part("For you", [f"- {need}" for need in data["needs"]]),
        *part("Not finished", [entry(item) for item in unfinished + groups["blocked"] + groups["failed"]]),
        *part("Decisions made without you", [f"- {decision}" for decision in data["decisions"]]),
        "## Contract",
        "",
        terms.summary(run.contract),
    ]
    return "\n".join(lines) + "\n"


def over(answer):
    return (
        f"The run is over: {answer.text}. End your turn now, without a summary: the report is written then, "
        "and you are asked to sum it up for the owner."
    )


def tell(run):
    answer = run.answer()
    return over(answer) if answer.stop else f"Continue: {answer.text}"


def draft(run, args):
    if run.running:
        raise Problem("A run is already running here. Resume it, or the owner stops it with /autopilot:autopilot stop")
    try:
        data = json.loads(sys.stdin.read())
    except ValueError as error:
        raise Problem(f"The draft is not JSON: {error}") from error
    if isinstance(data, dict) and not data.get("base"):
        data["base"] = work.base_branch(run.root)
    full = terms.complete(data)
    if not work.exists(run.root, full["base"]):
        raise Problem(f"base: there is no local branch {full['base']}")
    if full["source"]["kind"] in terms.OWN:
        lists.ready(run.root, full["source"]["kind"])
    state.write(run.folder / "contract.json", full)
    return f"{terms.summary(full)}\n\nTo ask the owner for approval: approve {terms.digest(full)[:12]}"


def approve(run, args):
    if run.running:
        alive = "is running" if run.alive else "was interrupted: resume it, or the owner stops it"
        raise Problem(f"A run {alive}")
    if run.draft is None:
        raise Problem("There is no draft to approve")
    full = terms.complete(run.draft)
    digest = terms.digest(full)
    if len(args.digest) < 12 or not digest.startswith(args.digest):
        raise Problem("This is not the contract that was shown: draft it again")
    if not work.exists(run.root, full["base"]):
        raise Problem(f"base: there is no local branch {full['base']}")
    if not state.shown(args.session, run.root, digest[:12]):
        raise Problem(
            "The owner has not been asked about this contract. Run this command alone and written out, "
            "so that autopilot's hook shows it to them"
        )
    state.remember(args.session, run.root)
    now = time.time()
    run.contract = full
    run.data = {
        "id": datetime.now().strftime("%Y-%m-%d-%H%M%S"),
        "status": "running",
        "stop_reason": None,
        "stop_asked": None,
        "announced": False,
        "session": args.session,
        "terms": full,
        "nudges": {"facts": "", "count": 0},
        "base": full["base"],
        "released": None,
        "started": now,
        "paused": 0,
        "ended": None,
        "report": None,
        "baseline": False,
        "goal_met": False,
        "source": {"state": "open", "note": "", "empty_looks": 0},
        "items": [],
        "decisions": [],
        "needs": [],
    }
    state.beat(run.folder)
    run.save()
    return f"The run has started. {tell(run)}"


def baseline(run, args):
    run.need()
    with state.locked(run.folder):
        run.load()
        run.need()
        run.follow_owner()
    checked = work.baseline(
        run.root,
        run.data["base"],
        run.contract["checks"],
        run.contract["stop"]["goal_check"],
        beat=lambda: state.beat(run.folder),
    )
    with state.locked(run.folder):
        run.load()
        run.need()
        if not checked.passed and not run.data["baseline"]:
            run.add("Make the checks pass", first=True)["note"] = line(checked.report)[:500]
        run.data.update(baseline=True, goal_met=checked.goal_met)
        run.save()
    return f"{checked.report}\n{tell(run)}"


def add(run, args):
    run.need()
    title, ref = text_of(args.title, "The title"), line(args.ref)
    if run.own_list:
        ref = ref or title  # an entry may be split into several items, until one of them is given up or all are done
    for item in run.data["items"]:
        parts = run.own_list and item["status"] not in ("blocked", "failed") and not item.get("settled")
        if (ref and item["ref"] == ref and not parts) or item["title"].casefold() == title.casefold():
            raise Problem(f"Item {item['id']} is already that work: {item['title']} {item['ref']} ({item['status']})")
    if run.own_list:
        lists.find(run.root, run.own_list, ref)
    item = run.add(title, ref, args.first)
    run.save()
    return f"Added item {item['id']}: {title}"


def next_item(run, args):
    run.need()
    answer = run.answer()
    if answer.stop:
        raise Problem(over(answer))
    if not run.data["baseline"]:
        raise Problem(answer.text)
    waiting = sorted((i for i in run.data["items"] if i["status"] in OPEN), key=lambda i: i["status"] != "doing")
    if not waiting:
        raise Problem(answer.text)
    run.follow_owner()
    item = waiting[0]
    opened = work.open_work(run.root, run.folder, run.data["base"], f"{run.data['id']}/{item['id']}")
    item.update(status="doing", worktree=str(opened.path), branch=opened.branch)
    run.save()
    lines = [
        f"Item {item['id']}: {item['title']}" + (f" ({item['ref']})" if item["ref"] else ""),
        f"Worktree: {opened.path}",
        f"Branch: {opened.branch}",
    ]
    if item["note"]:
        lines.append(f"Known so far: {item['note']}")
    if opened.conflicts:
        lines.append(f"First settle the merge conflicts in: {', '.join(opened.conflicts)}")
    return "\n".join(lines)


def check(run, args):
    run.need()
    item = run.item(args.item, "doing")
    if item["tries"] >= TRIES:
        raise Problem(
            f"The checks of item {item['id']} failed {TRIES} times: `fail` it, or `block` it if the owner can help"
        )
    checked = work.check(
        run.root,
        Path(item["worktree"]),
        run.contract["checks"],
        run.contract["stop"]["goal_check"],
        beat=lambda: state.beat(run.folder),
    )
    with state.locked(run.folder):
        run.load()
        run.need()
        item = run.item(args.item, "doing")
        item.update(
            verified=checked.commit if checked.passed else None,
            checks=checked.report,
            goal_met=checked.goal_met,
            tries=item["tries"] + (not checked.passed),
        )
        run.save()
    if not checked.passed:
        raise Problem(checked.report)
    return f"{checked.report}\nThe checks passed on {checked.commit[:10]}."


def ship(run, args):
    run.need()
    evidence, item = text_of(args.evidence, "The evidence"), run.item(args.item, "doing")
    path = Path(item["worktree"])
    run.follow_owner()
    if not (item["shipping"] and work.contains(run.root, work.ref(work.LINE), item["shipping"])):
        item["shipping"] = work.ready(run.root, path, run.data["base"], item["verified"])
        run.save()  # should this be cut off, the next `ship` sees that the commit was collected
    work.collect(run.root, item["shipping"])
    landed = work.land(run.root, run.data["base"])
    item.update(status="shipped", commit=item["shipping"], evidence=evidence, note="", closed=time.time())
    run.data["goal_met"] = item["goal_met"]
    run.save()
    review = "pull-request" in run.contract["allowed"]
    kept = work.close_work(run.root, path, item["branch"], keep=review)
    item.update(worktree="", note=f"later changes were not shipped: {kept.text}" if kept.branch else "")
    run.settle()
    run.save()
    branch = f"\nBranch for its pull request: {item['branch']}" if review else ""
    return f"Shipped {item['commit'][:10]}: {landed.note}.{branch}\n{tell(run)}"


def keep_plan(run, args):
    """Close an item with a plan that is not to be committed: it goes where the owner's other plans wait."""
    run.need()
    if run.contract["job"] not in PLANNING:
        raise Problem(
            f"Only a run that plans can close an item with a plan, not one with the job {run.contract['job']}"
        )
    evidence, item = text_of(args.evidence, "The evidence"), run.item(args.item, "doing")
    folder = Path(item["worktree"]).resolve()
    path = (folder / args.file).resolve()
    if folder not in path.parents or path.suffix != ".md" or not path.is_file():
        raise Problem(f"{args.file} must be a Markdown file in the item's worktree, {folder}")
    if state.git_ok(folder, "ls-files", "--error-unmatch", "--", str(path)):
        raise Problem(f"{args.file} is committed. `ship` a plan the project commits; take any other out of the commit")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Problem(f"{path} cannot be read: {error}") from error
    if not text.strip():
        raise Problem(f"{args.file} is empty")
    place = lists.add_plan(run.root, text, item["ref"] if run.own_list == "backlog" else None, path.name)
    item.update(status="shipped", plan=place, evidence=evidence, note="", closed=time.time())
    run.save()
    path.unlink()
    kept = work.close_work(run.root, folder, item["branch"])
    item.update(worktree="", note=f"other changes were not shipped: {kept.text}" if kept.branch else "")
    run.settle()
    run.save()
    return f"The plan is kept in {place}.\n{tell(run)}"


def block(run, args):
    run.need()
    item, needs = run.item(args.item, "todo", "doing"), text_of(args.needs, "What it needs")
    run.close(item, "blocked", f"Needs you: {needs}")
    run.data["needs"].append(f"{item['title']}: {needs}")
    run.save()
    return tell(run)


def fail(run, args):
    run.need()
    run.close(run.item(args.item, "doing"), "failed", text_of(args.reason, "The reason"))
    run.save()
    return tell(run)


def source(run, args):
    run.need()
    found = run.data["source"]
    if args.state == "unreachable":
        found["note"] = text_of(args.note, "--note, what happened")
    found["empty_looks"] = found["empty_looks"] + 1 if args.state == "empty" else 0
    found["state"] = args.state
    run.save()
    return tell(run)


def log(run, args):
    run.need()
    run.data["decisions"].append(text_of(args.text, "The decision"))
    run.save()
    return "Logged."


def for_you(run, args):
    run.need()
    run.data["needs"].append(text_of(args.text, "What only the owner can do"))
    run.save()
    return "Noted for the owner."


def resume(run, args):
    run.need()
    if run.data["session"] != args.session:
        if run.alive:
            raise Problem(run.elsewhere())
        state.remember(args.session, run.root)
        run.data["session"] = args.session
    run.take_back()
    return f"{terms.summary(run.contract)}\n\n{items(run)}\n\n{tell(run)}"


def items(run):
    return "\n".join(
        f"{item['id']}. [{item['status']}] {item['title']}" + (f": {item['note']}" if item["note"] else "")
        for item in run.data["items"]
    )


def status(run, args):
    if run.data is None:
        return "No run has been started here."
    if not run.running:
        return f"The last run stopped: {run.data['stop_reason']}\nReport: {run.data['report']}"
    pulse = "working" if run.alive else "interrupted, it can be resumed"
    return f"{terms.summary(run.contract)}\n\nState: {pulse}\n{items(run)}\n\n{tell(run)}"


def stop(run, args):
    run.need()
    run.data["stop_asked"] = line(args.reason)
    path = run.finish(run.answer().text)
    return f"Stopped. Report: {path}"


def show_decision(run, args):
    run.need()
    return tell(run)


def show_report(run, args):
    if run.running or run.data is None:
        raise Problem("A report is written when a run ends")
    return Path(run.data["report"]).read_text(encoding="utf-8")


SLOW = (baseline, check)  # these hold the lock only while they record a result
READS = (status, show_decision, show_report)


def parser():
    top = argparse.ArgumentParser(prog="autopilot.py", description=__doc__.splitlines()[0])
    commands = top.add_subparsers(required=True, metavar="command")

    def command(name, action, text):
        found = commands.add_parser(name, help=text)
        found.set_defaults(action=action)
        return found

    command("draft", draft, "save a contract, read as JSON from standard input")
    found = command("approve", approve, "start the run the owner approves")
    found.add_argument("digest")
    found.add_argument("--session", required=True)
    command("baseline", baseline, "check the starting point")
    found = command("add", add, "add an item of work")
    found.add_argument("title")
    found.add_argument("--ref", default="", help="its ticket, issue or line")
    found.add_argument("--first", action="store_true")
    command("next", next_item, "open the next item in its worktree")
    command("check", check, "run the checks on an item's commit").add_argument("item")
    found = command("ship", ship, "land an item whose checks passed")
    found.add_argument("item")
    found.add_argument("--evidence", required=True)
    found = command("plan", keep_plan, "close an item with a plan that is not committed")
    found.add_argument("item")
    found.add_argument("file", help="the plan, in the item's worktree")
    found.add_argument("--evidence", required=True)
    found = command("block", block, "put aside an item that only the owner can move")
    found.add_argument("item")
    found.add_argument("--needs", required=True)
    found = command("fail", fail, "give up on an item")
    found.add_argument("item")
    found.add_argument("--reason", required=True)
    found = command("source", source, "say what looking for more work found")
    found.add_argument("state", choices=("empty", "unreachable"))
    found.add_argument("--note", default="")
    command("log", log, "log a decision made without the owner").add_argument("text")
    command("for-you", for_you, "note something only the owner can do").add_argument("text")
    command("decide", show_decision, "say whether the run goes on")
    command("resume", resume, "take over an interrupted run").add_argument("--session", required=True)
    command("status", status, "show the run")
    command("stop", stop, "end the run, for the owner").add_argument("--reason", default="")
    command("report", show_report, "show the last report")
    return top


def main(words=None):
    args = parser().parse_args(words)
    try:
        run = Run()
        if args.action in READS:
            print(args.action(run, args))
            return 0
        state.prepare(run.root)
        if args.action in SLOW:
            print(args.action(run, args))
        else:
            with state.locked(run.folder):
                run.load()
                print(args.action(run, args))
        if run.running:
            state.beat(run.folder)
    except (Problem, terms.Invalid) as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


def leave(number, frame):
    """Ended from outside: unwind, so that running checks and their worktree go too."""
    raise SystemExit(128 + number)


if __name__ == "__main__":
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, leave)
    sys.exit(main())
