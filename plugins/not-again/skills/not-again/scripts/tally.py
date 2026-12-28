#!/usr/bin/env python3
"""Check a scores CSV and print pass rates, with a before/after comparison when two runs are named.

Read-only: reads one CSV, prints Markdown to stdout, makes no network calls. Python 3.9+, standard library only.

  tally.py scores.csv
  tally.py scores.csv --before baseline --after rule-change
"""

import argparse
import csv
import sys
from collections import defaultdict
from math import comb

COLUMNS = ["run", "check", "client", "session", "turn", "line", "score", "corrected", "evidence"]
SCORES = ("pass", "miss", "insufficient")
MIN_SCORED = 10
MIN_SESSIONS = 3
ALPHA = 0.05


class ScoreError(Exception):
    """Something in the CSV must be fixed before any number is reported."""


def load(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if reader.fieldnames != COLUMNS:
                raise ScoreError("the first line must be exactly: " + ",".join(COLUMNS))
            rows = [(reader.line_num, row) for row in reader]
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise ScoreError(f"cannot read {path}: {error}") from error
    if not rows:
        raise ScoreError("the file has no scores")
    problems, seen = [], {}
    for number, row in rows:
        if None in row or None in row.values():
            problems.append(f"line {number}: wrong number of columns (quote evidence that contains a comma)")
            continue
        for key in COLUMNS:
            row[key] = row[key].strip()
        empty = [key for key in COLUMNS if not row[key]]
        if empty:
            problems.append(f"line {number}: empty {', '.join(empty)}")
        if row["score"] not in SCORES:
            problems.append(f"line {number}: score must be one of {', '.join(SCORES)}, not {row['score']!r}")
        if row["corrected"] not in ("yes", "no"):
            problems.append(f"line {number}: corrected must be yes or no")
        for key in ("turn", "line"):
            if row[key] and not (row[key].isdecimal() and int(row[key]) > 0):
                problems.append(f"line {number}: {key} must be a whole number above 0")
        place = tuple(row[key] for key in ("check", "client", "session", "turn", "line"))
        if place in seen:
            problems.append(f"line {number}: same check and place as line {seen[place]}; score each opportunity once")
        seen.setdefault(place, number)
    if problems:
        raise ScoreError("fix these first:\n  " + "\n  ".join(problems))
    return [row for _, row in rows]


def fisher(a, b, c, d):
    """Two-sided Fisher exact p-value for the table [[a, b], [c, d]]."""
    first, passed, total = a + b, a + c, a + b + c + d
    if not total:
        return 1.0
    weights = {
        k: comb(passed, k) * comb(total - passed, first - k)
        for k in range(max(0, first + passed - total), min(first, passed) + 1)
    }
    return sum(w for w in weights.values() if w <= weights[a]) / comb(total, first)


def holm(values):
    """Holm-adjusted p-values: testing many checks at once makes a lucky one more likely."""
    adjusted, highest = {}, 0.0
    for rank, (key, value) in enumerate(sorted(values.items(), key=lambda item: item[1])):
        highest = max(highest, min(1.0, value * (len(values) - rank)))
        adjusted[key] = highest
    return adjusted


def group(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    return groups


def count(rows):
    passed = sum(row["score"] == "pass" for row in rows)
    missed = [row for row in rows if row["score"] == "miss"]
    scored = passed + len(missed)
    return {
        "passed": passed,
        "missed": len(missed),
        "scored": scored,
        "unclear": len(rows) - scored,
        "corrected": sum(row["corrected"] == "yes" for row in rows),
        "sessions": len({(row["client"], row["session"]) for row in rows if row["score"] != "insufficient"}),
        "miss_sessions": len({(row["client"], row["session"]) for row in missed}),
        "rate": f"{passed}/{scored} ({100 * passed / scored:.0f}%)" if scored else "none scored",
    }


def cell(value):
    return " ".join(str(value).replace("|", "/").split())


def table(headings, rows):
    lines = ["| " + " | ".join(headings) + " |", "|" + "---|" * len(headings)]
    return "\n".join(lines + ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows])


def results(rows):
    body = []
    for (run, check, client), items in sorted(group(rows, "run", "check", "client").items()):
        n = count(items)
        body.append(
            (
                run,
                check,
                client,
                n["rate"],
                n["missed"],
                n["miss_sessions"],
                n["unclear"],
                n["corrected"],
                n["sessions"],
            )
        )
    return table(
        [
            "Run",
            "Check",
            "Client",
            "Passed",
            "Misses",
            "Sessions with a miss",
            "Unclear",
            "Corrected by user",
            "Sessions scored",
        ],
        body,
    )


def comparison(rows, before, after):
    runs = {row["run"] for row in rows}
    unknown = [run for run in (before, after) if run not in runs]
    if unknown or before == after:
        raise ScoreError(f"name two different runs from this file; it has: {', '.join(sorted(runs))}")
    sides = {name: group([r for r in rows if r["run"] == name], "check", "client") for name in (before, after)}
    shared = sorted(set(sides[before]) & set(sides[after]))
    pairs = {key: (count(sides[before][key]), count(sides[after][key])) for key in shared}
    enough = {
        key: all(side["scored"] >= MIN_SCORED and side["sessions"] >= MIN_SESSIONS for side in pair)
        for key, pair in pairs.items()
    }
    values = holm(
        {k: fisher(b["passed"], b["missed"], a["passed"], a["missed"]) for k, (b, a) in pairs.items() if enough[k]}
    )
    body = []
    for key, (b, a) in pairs.items():
        if not enough[key]:
            verdict, shown = "inconclusive: too little evidence", "not tested"
        else:
            shown = f"{values[key]:.3f}"
            better = a["passed"] * b["scored"] > b["passed"] * a["scored"]
            verdict = ("better" if better else "worse") if values[key] < ALPHA else "inconclusive: could be chance"
        body.append((*key, b["rate"], a["rate"], shown, verdict))
    parts = (
        [table(["Check", "Client", before, after, "Adjusted p", "Verdict"], body)]
        if body
        else ["No check was scored in both runs."]
    )
    alone = sorted(set(sides[before]) ^ set(sides[after]))
    if alone:
        parts.append(
            "Scored in one run only, so not compared: "
            + ", ".join(cell(f"{check} ({client})") for check, client in alone)
            + "."
        )
    parts.append(
        f"A verdict needs at least {MIN_SCORED} scored opportunities from {MIN_SESSIONS} sessions on each side and an adjusted p "
        f"below {ALPHA}. Turns in one session are related, so treat p as a guide. A difference shows that behaviour changed, "
        "not that the rule change caused it."
    )
    return "\n\n".join(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check and total agent rule scores.")
    parser.add_argument("scores", help="CSV with the columns " + ",".join(COLUMNS))
    parser.add_argument("--before", help="name of the earlier run")
    parser.add_argument("--after", help="name of the later run")
    args = parser.parse_args(argv)
    if bool(args.before) != bool(args.after):
        parser.error("--before and --after go together")
    try:
        rows = load(args.scores)
        output = "### Results\n\n" + results(rows)
        if args.before:
            output += "\n\n### Comparison\n\n" + comparison(rows, args.before, args.after)
    except ScoreError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
