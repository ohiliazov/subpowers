"""Local aggregations over Garmin calendar days."""

from datetime import date, timedelta
from statistics import fmean


class GarminError(Exception):
    pass


class Stop(GarminError):
    """Do not issue further requests."""


DAY = timedelta(days=1)
METRICS = {
    "daily": {
        "steps": ("movement.steps.value", 0, None),
        "resting_hr_bpm": ("heartRate.restingValue", 1, 300),
        "stress": ("stress.avgLevel", 0, 100),
        "body_battery_max": ("bodyBattery.maxValue", 5, 100),
    },
    "sleep": {"sleep_hours": ("sleepTimeSeconds", 1, 86400), "sleep_score": ("sleepScores.overall.value", 0, 100)},
    "hrv": {"overnight_hrv_ms": ("lastNightAvg", 1, None)},
    "activities": {},
}
COMMANDS = ("day", "weekly", "compare", "baseline", "check", "training")


def value(row, path, low=0, high=None):
    for part in path.split("."):
        if not isinstance(row, dict):
            return None
        row = row.get(part)
    if type(row) in (float, int) and low <= row <= (high if high is not None else 10**12):
        return row
    return None


def source_rows(client, source, start, end):
    result = {}
    cursor = start
    while cursor <= end:
        last = min(cursor + 27 * DAY, end)
        data = client.fetch(source, cursor.isoformat(), last.isoformat())
        if data is None:
            data = []
        elif source in ("daily", "hrv") and isinstance(data, dict):
            data = data.get("data" if source == "daily" else "hrvSummaries")
        if not isinstance(data, list):
            raise GarminError("Unexpected report structure.")
        for row in data:
            if not isinstance(row, dict):
                raise GarminError("Invalid report record.")
            try:
                if source == "activities":
                    day = date.fromisoformat(row["startTimeLocal"][:10])
                else:
                    day = date.fromisoformat(row["calendarDate"])
            except (KeyError, ValueError, TypeError):
                raise GarminError("Invalid report date.") from None
            if not cursor <= day <= last:
                raise GarminError("Report date outside requested range.")
            if source != "activities" and day in result:
                raise GarminError("Duplicate daily record.")
            result.setdefault(day, []).append(row)
        cursor = last + DAY
    return result


def summarize_activities(rows, sport):
    groups = {}
    for row in rows:
        kind = row.get("activityType")
        name = kind.get("typeKey") if isinstance(kind, dict) else kind
        if not isinstance(name, str) or not name:
            name = "unknown"
        if sport and name != sport:
            continue
        groups.setdefault(name, []).append(row)
    result = {"count": sum(map(len, groups.values())), "sports": {}}
    for name, items in groups.items():
        stats = {"count": len(items)}
        for path, unit, scale in [("duration", "minutes", 60), ("distance", "km", 1000)]:
            observed = [n for r in items if (n := value(r, path)) is not None]
            stats[unit] = round(sum(observed) / scale, 3) if observed else None
            stats[unit + "_missing"] = len(items) - len(observed)
        result["sports"][name] = stats
    return result


def period(records, start, end, sport):
    out = {"start": str(start), "end": str(end), "days": (end - start).days + 1, "metrics": {}, "coverage": {}}
    for source, days in records.items():
        rows = [row for day, entries in days.items() if start <= day <= end for row in entries]
        out["coverage"][source] = len(rows)
        if source == "activities":
            out["activities"] = summarize_activities(rows, sport)
            continue
        for name, (field, low, high) in METRICS[source].items():
            points = []
            for row in rows:
                if source == "daily" and row.get("includesWellnessData") is False:
                    continue
                if source == "sleep" and row.get("sleepWindowConfirmationType") in ("unconfirmed", "off_wrist"):
                    continue
                n = value(row, field, low, high)
                if n is not None:
                    points.append(n / 3600 if name == "sleep_hours" else n)
            out["metrics"][name] = {"mean": round(fmean(points), 3) if points else None, "observed_days": len(points)}
    return out


def report(client, command, end, days, today, zone, sport):
    widths = {
        "day": [1],
        "check": [7],
        "weekly": [7, 7],
        "compare": [days, days],
        "training": [days, days],
        "baseline": [1, 7, 28, 90],
    }[command]
    current_start = end - (widths[0] - 1) * DAY
    start = current_start - max(widths[1:], default=0) * DAY
    records = {}
    errors = {}
    stopped = False
    for source in ["activities"] if command == "training" else METRICS:
        if stopped:
            errors[source] = "Skipped after stop."
            continue
        try:
            records[source] = source_rows(client, source, start, end)
        except GarminError as exc:
            errors[source] = str(exc)
            stopped = isinstance(exc, Stop)
    result = {"timezone": zone, "errors": errors, "includes_today": start <= today <= end}
    if command == "check":
        result.update(
            start=str(start),
            end=str(end),
            sources={
                k: {"status": "records" if v else "empty", "days": len(v), "records": sum(map(len, v.values()))}
                for k, v in records.items()
            },
        )
        return result
    current = period(records, current_start, end, sport)
    result["current"] = current
    for width in widths[1:]:
        prior = period(records, current_start - width * DAY, current_start - DAY, sport)
        prior["current_minus_prior"] = {
            name: round(data["mean"] - prior["metrics"][name]["mean"], 3)
            for name, data in current["metrics"].items()
            if data["mean"] is not None and prior["metrics"][name]["mean"] is not None
        }
        result[f"previous_{width}_days"] = prior
    return result


def compare_activities(client, first, second):
    summaries = []
    for ident in (first, second):
        row = client.fetch("activity", ident)
        if (
            not isinstance(row, dict)
            or str(row.get("activityId")) != ident
            or not isinstance(row.get("summaryDTO"), dict)
        ):
            raise GarminError("Unexpected activity detail.")
        summary = row["summaryDTO"]
        metrics = {}
        for path, name, scale in [
            ("distance", "km", 1000),
            ("duration", "minutes", 60),
            ("averageHR", "avg_hr_bpm", 1),
            ("averagePower", "avg_power_w", 1),
        ]:
            number = value(summary, path, 1 if path == "averageHR" else 0)
            metrics[name] = None if number is None else round(number / scale, 3)
        summaries.append(metrics)
    a, b = summaries
    return {
        "first": a,
        "second": b,
        "second_minus_first": {
            key: round(b[key] - a[key], 3) for key in a if a[key] is not None and b[key] is not None
        },
    }


def format_check(result, from_keychain=False):
    sources = result["sources"]
    errors = result["errors"]
    if not sources:
        title = "Garmin check failed. No data sources could be checked."
    elif errors:
        title = "Garmin responded, but some checks failed."
    elif not any(item["records"] for item in sources.values()):
        title = "Garmin connection successful. No records found for these dates."
    else:
        title = "Garmin connection successful. All four checks passed."
    start = date.fromisoformat(result["start"])
    end = date.fromisoformat(result["end"])
    lines = [title, f"{start:%b %d, %Y} through {end:%b %d, %Y}"]
    names = {"daily": "Daily health", "sleep": "Sleep", "hrv": "Heart rate variability", "activities": "Activities"}
    for key, name in names.items():
        if key in errors:
            reason = errors[key]
            if reason == "Skipped after stop.":
                reason = "Skipped because an earlier request failed."
            lines.append(f"{name} — {reason}")
            continue
        item = sources[key]
        days = item["days"]
        count = item["records"]
        if not count:
            details = "No records for these dates"
        elif key == "activities":
            details = f"{count} {'activity' if count == 1 else 'activities'} on {days} {'day' if days == 1 else 'days'}"
        else:
            details = f"{days} of 7 days"
        lines.append(f"{name} — {details}")
    if sources and not any(item["records"] for item in sources.values()):
        lines.append("If you expected records, sync your device with Garmin Connect and check the dates.")
    if from_keychain:
        lines.append(f"Used your saved {from_keychain} entry. Future Garmin requests may ask for permission.")
    else:
        lines.append(
            "Used GARMIN_PERSONAL_API_KEY for this session. This check did not save your key. Future chats need the host to supply it again."
        )
    return "\n".join(lines)
