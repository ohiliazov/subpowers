"""Read Garmin Connect Personal API data without third-party dependencies."""

import argparse
import datetime
import http.client
import io
import json
import os
import re
import shlex
import ssl
import subprocess
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import garmin_desktop as desktop
import garmin_reports as reports

HOST = "personal.connectapi.garmin.com"
TOKEN = "/personalapitoken-service/personal-api/personal-api-key/token"
RANGES = {
    "activities": "/activitylist-service/activities/search/activities",
    "daily": "/usersummary-service/v2/dailysummaries",
    "sleep": "/sleep-service/sleep/dailySleepSummariesByDate",
    "hrv": "/hrv-service/hrv/daily/{start}/{end}",
    "weight": "/weight-service/weight/range/{start}/{end}?includeAll=true",
    "weight-all": "/weight-service/weight/all/{start}/{end}",
    "weight-goals": "/goal-service/goal/user/effective/weightgoal/{start}/{end}",
    "vo2max": "/metrics-service/metrics/maxmet/daily/{start}/{end}",
    "wellness": "/wellnessactivity-service/activity/summary/range/{start}/{end}",
    "body-battery": "/wellness-service/wellness/bodyBattery/reports/daily",
    **{
        name: "/usersummary-service/stats/" + name + "/daily/{start}/{end}" for name in ("hydration", "stress", "steps")
    },
}
SINGLE = {
    "sleep-detail": "/sleep-service/sleep/dailySleep?date={start}",
    "daily-detail": "/usersummary-service/usersummary/daily?calendarDate={start}",
    "hrv-detail": "/hrv-service/hrv/{start}",
    "heart-rate": "/wellness-service/wellness/dailyHeartRate?date={start}",
    "spo2": "/wellness-service/wellness/daily/spo2acclimation/{start}",
    "fitness-age": "/fitnessage-service/fitnessage/v2/{start}",
    "food": "/nutrition-service/food/logs/{start}",
    "cycle": "/periodichealth-service/menstrualcycle/summary/{start}",
    "cycle-day": "/periodichealth-service/menstrualcycle/dayview/{start}?todayDate={today}",
}
STATIC = {
    "profile": "/userprofile-service/userprofile/settings",
    "zones": "/biometric-service/heartRateZones/v2",
    "activity-types": "/activity-service/activity/activityTypes/simple",
}
BY_ID = {
    "activity": "/activity-service/activity/{start}",
    "workouts": "/activity-service/activity/{start}/workouts",
    "download": "/download-service/files/activity/{start}",
}
PATHS = RANGES | SINGLE | STATIC | BY_ID
MAX_BYTES = 8 * 1024 * 1024
PAGE = 100


GarminError = reports.GarminError


class Rejected(reports.Stop):
    pass


def request(path, authorization, binary=False):
    # HTTPSConnection uses system trust and never follows redirects.
    # Avoid enabling session key logging via an inherited SSLKEYLOGFILE.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = http.client.HTTPSConnection(HOST, timeout=30, context=context)
    headers = {"Authorization": authorization, "Accept": "*/*" if path == TOKEN else "application/json"}
    if binary:
        headers["Accept"] = "application/zip, application/x-zip-compressed, application/octet-stream"
    try:
        conn.request("POST" if path == TOKEN else "GET", path, headers=headers)
        response = conn.getresponse()
        if response.status == 429:
            raise reports.Stop("Garmin rate limit reached. Wait before trying again.")
        if response.status == 401:
            raise Rejected("Garmin rejected the credentials. Check that your personal key is current and try again.")
        if response.status == 403:
            raise reports.Stop("Garmin denied access. Check your Garmin account permissions.")
        if response.status == 204 and path != TOKEN:
            return b""
        if 500 <= response.status < 600:
            raise GarminError("Garmin could not complete the request. Try again later.")
        if response.status != 200:
            raise GarminError(f"Garmin returned HTTP {response.status}.")
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise GarminError("Response exceeds 8 MiB. Request a shorter period.")
        if not body or response.length:
            raise GarminError("Incomplete Garmin response.")
        return body
    except (OSError, http.client.HTTPException):
        raise GarminError("Could not reach Garmin securely. Check your internet connection and try again.") from None
    finally:
        conn.close()


KEYCHAIN_ITEM = ["-s", "Subpowers Garmin", "-a", "personal"]
SECURITY = "/usr/bin/security"


def read_keychain():
    try:
        result = subprocess.run(
            [SECURITY, "find-generic-password", *KEYCHAIN_ITEM, "-w"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=90,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise GarminError("Could not open Mac Keychain. Unlock your Mac and retry the Garmin request.") from None
    if result.returncode == 44:
        raise GarminError("No Garmin key found in Mac Keychain. Ask the Garmin skill to connect.")
    if result.returncode:
        raise GarminError("Mac Keychain access failed. Unlock it and allow the Garmin request when prompted.")
    try:
        return result.stdout.rstrip(b"\r\n").decode("ascii")
    except UnicodeError:
        raise GarminError("The saved Garmin key is invalid. Replace it in Keychain Access.") from None


ENV_NAME = "GARMIN_PERSONAL_API_KEY"


def environment_key(required=False):
    key = os.environ.pop(ENV_NAME, None)
    if key is None:
        if required:
            raise GarminError("This session did not supply GARMIN_PERSONAL_API_KEY. Keychain was not used.")
    elif not re.fullmatch(r"[!-~]{1,4096}", key):
        raise GarminError("The supplied GARMIN_PERSONAL_API_KEY is empty or malformed. Check its source.")
    return key


class Client:
    def __init__(self, candidate=None, *, env_only=False):
        self.key = candidate if candidate is not None else environment_key(required=env_only)
        self.from_keychain = None
        if self.key is None and sys.platform == "darwin":
            self.key = read_keychain()
            self.from_keychain = "Mac Keychain"
        if not re.fullmatch(r"[!-~]{1,4096}", self.key or ""):
            raise GarminError("No valid key was provided. Ask the Garmin skill for private setup.")
        self.tokens = []
        self.refresh()

    def refresh(self):
        try:
            token = request(TOKEN, "ApiKey " + self.key).strip()
        except GarminError as exc:
            raise reports.Stop(str(exc)) from None
        if not re.fullmatch(rb"[A-Za-z0-9._~+/-]{1,16384}=*", token):
            raise reports.Stop("Invalid Garmin token response.")
        self.tokens.append(token.decode("ascii"))

    def get(self, path, binary=False):
        try:
            return request(path, "Bearer " + self.tokens[-1], binary)
        except Rejected:
            if len(self.tokens) > 1:
                raise
            self.refresh()
            return request(path, "Bearer " + self.tokens[-1], binary)

    def protect(self, output):
        for secret in [self.key, *self.tokens]:
            if json.dumps(secret)[1:-1] in output:
                raise reports.Stop("Blocked a response containing credentials.")

    def fetch(self, resource, start=None, end=None, today=None):
        template = PATHS[resource]
        path = template.format(start=start, end=end, today=today)
        params = {}
        if resource in RANGES and "{start}" not in template:
            params.update(startDate=start, endDate=end)
        rows = []
        seen = set()
        for _ in range(20):
            if resource == "activities":
                params.update(start=len(rows), limit=PAGE)
            body = self.get(path + ("?" + urlencode(params) if params else ""))
            try:
                data = json.loads(body.decode("utf-8")) if body else None
                self.protect(json.dumps(data, allow_nan=False))
            except (ValueError, RecursionError):
                raise GarminError("Invalid JSON from Garmin.") from None
            if data is not None and not isinstance(data, (list, dict)):
                raise GarminError("Unexpected Garmin response.")
            if resource != "activities":
                return data
            if data is None:
                return rows
            if not isinstance(data, list) or len(data) > PAGE:
                raise GarminError("Unexpected activities page.")
            for row in data:
                ident = str(row.get("activityId")) if isinstance(row, dict) else ""
                if not re.fullmatch("[0-9]+", ident) or ident in seen:
                    raise GarminError("Missing or repeated Garmin activity ID. Request a shorter period.")
                seen.add(ident)
            rows.extend(data)
            if len(data) < PAGE:
                return rows
        raise GarminError("Pagination limit reached. Request a shorter period.")

    def download(self, ident, target):
        body = self.get(BY_ID["download"].format(start=ident), True)
        try:
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                files = [f for f in archive.infolist() if f.filename.lower().endswith(".fit")]
                if len(files) != 1 or files[0].file_size > 32 * 1024 * 1024:
                    raise GarminError("Expected one FIT entry up to 32 MiB.")
                entry = files[0]
                if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise GarminError("Unsupported FIT compression.")
                fit = archive.read(entry)
        except (zipfile.BadZipFile, RuntimeError, ValueError, OSError, EOFError, zlib.error):
            raise GarminError("Invalid Garmin ZIP file.") from None
        if (
            fit[8:12] != b".FIT"
            or len(fit) < 14
            or fit[0] not in (12, 14)
            or len(fit) != fit[0] + int.from_bytes(fit[4:8], "little") + 2
        ):
            raise GarminError("Invalid FIT header or size.")
        if any(s.encode() in fit for s in [self.key, *self.tokens]):
            raise GarminError("Blocked a file containing credentials.")
        # Publish only a complete private file. Hard links never replace a destination.
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            temp = Path(folder) / "activity.fit"
            with open(temp, "xb", opener=lambda file, flags: os.open(file, flags, 0o600)) as stream:
                stream.write(fit)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temp, target)
        return {"bytes": len(fit)}


def project(data, fields):
    if isinstance(data, list):
        return [project(item, fields) for item in data]
    if data is None:
        return None
    if not isinstance(data, dict):
        raise GarminError("Field selection expected an object.")
    selected = {}
    for name, children in fields.items():
        if name in data:
            selected[name] = project(data[name], children) if children else data[name]
    return selected


CONNECTION_COMMANDS = ("connect", "reconnect", "disconnect")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "resource",
        choices=[
            *CONNECTION_COMMANDS,
            *PATHS,
            *reports.COMMANDS,
            "compare-activities",
            "capabilities",
            "setup",
            "environment",
            "verify",
        ],
    )
    parser.add_argument("start", nargs="?", help="ISO date or activity ID")
    parser.add_argument("end", nargs="?", help="inclusive ISO date")
    parser.add_argument("--timezone", default=os.getenv("GARMIN_TIMEZONE"), help="IANA timezone")
    parser.add_argument("--days", type=int, choices=range(1, 91), metavar="1..90")
    parser.add_argument("--sport", help="exact Garmin type key for training")
    parser.add_argument("--fields", help="comma-separated dotted JSON paths")
    parser.add_argument("--output", type=Path, help="new .fit file")
    parser.add_argument("--json", action="store_true", help="Return machine-readable check results")
    parser.add_argument(
        "--env-only", action="store_true", help="Require GARMIN_PERSONAL_API_KEY without Keychain fallback"
    )
    args = parser.parse_args(argv)
    cmd = args.resource
    if args.days is not None and cmd not in ("training", "compare"):
        parser.error("--days requires training or compare")
    if args.sport is not None and (cmd != "training" or not re.fullmatch("[a-zA-Z0-9_-]{1,80}", args.sport)):
        parser.error("--sport requires training and a Garmin sport key")
    if (args.output is not None) != (cmd == "download") or (args.output and args.output.suffix.lower() != ".fit"):
        parser.error("Only download requires --output FILE.fit")
    fields = {}
    if args.fields is not None:
        if cmd not in PATHS or cmd == "download":
            parser.error("--fields requires a JSON endpoint")
        for field in args.fields.split(","):
            if not re.fullmatch(r"[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+){0,12}", field):
                parser.error("Invalid field path")
            node = fields
            for part in field.split("."):
                node = node.setdefault(part, {})
    if (cmd in STATIC or cmd in ("capabilities", "setup", "environment", "verify")) and args.start:
        parser.error("This command takes no date")
    if cmd == "environment":
        try:
            environment_key(required=True)
        except GarminError as exc:
            parser.exit(1, f"{exc}\n")
        print("This session supplied GARMIN_PERSONAL_API_KEY. Garmin access and future availability are unverified.")
        return
    if cmd == "verify":
        try:
            client = Client(env_only=args.env_only)
        except GarminError as exc:
            parser.exit(1, f"Garmin sign-in failed. {exc}\n")
        except OSError:
            parser.exit(1, "Could not establish a secure connection to Garmin.\n")
        source = client.from_keychain or ENV_NAME
        print(f"Garmin accepted the key from {source} in this session. No health data was requested.")
        return
    if args.env_only and cmd in (*CONNECTION_COMMANDS, "setup"):
        parser.error("Manage environment credentials through the host's private settings.")
    if cmd in CONNECTION_COMMANDS:
        if args.start or args.end or args.json:
            parser.error("Connection commands take no extra arguments.")
        try:
            if ENV_NAME in os.environ:
                raise GarminError(
                    "An environment key is configured. Change or remove it at its source. Keychain was not changed."
                )
            elif cmd == "disconnect":
                desktop.disconnect()
            else:
                desktop.connect(Client, replace=cmd == "reconnect")
        except GarminError as exc:
            parser.exit(1, f"{exc}\n")
        return
    if cmd == "setup":
        reader = Path(__file__).resolve()
        prompt = reader.with_name("session-key.sh")
        if not prompt.is_file() or any(ord(c) < 32 or ord(c) == 127 for c in str(reader)):
            parser.exit(1, "Invalid installation path or missing prompt. Reinstall Garmin.\n")
        source = "source " + shlex.quote(str(prompt))
        check = shlex.join([sys.executable, "-I", str(reader), "check"])
        commands = {"private_check": f"({source} && {check})", "session": source, "check": check}
        if sys.platform == "darwin":
            commands["connect_mac"] = (
                shlex.join([SECURITY, "add-generic-password", *KEYCHAIN_ITEM, "-T", "", "-w"])
                + " && echo 'Saved to Mac Keychain. Return to your chat and ask Garmin to check your connection.'"
            )
        print(json.dumps(commands))
        return
    if cmd == "capabilities":
        print(
            json.dumps(
                {
                    "range": list(RANGES),
                    "date": list(SINGLE),
                    "id": list(BY_ID),
                    "no_args": list(STATIC),
                    "reports": [*reports.COMMANDS, "compare-activities"],
                }
            )
        )
        return
    try:
        zone = ZoneInfo(args.timezone) if args.timezone else None
        today = datetime.datetime.now(zone).date()
    except (ValueError, ZoneInfoNotFoundError, OSError):
        parser.error("Unknown timezone. Use an installed IANA name.")
    start, end = args.start, args.end
    if end and cmd not in RANGES and cmd != "compare-activities":
        parser.error("Unexpected second argument")
    if cmd in BY_ID or cmd == "compare-activities":
        ids = [start, end] if cmd == "compare-activities" else [start]
        if len(set(ids)) != len(ids) or any(
            not re.fullmatch("[1-9][0-9]{0,18}", ident or "") or int(ident) > 2**63 - 1 for ident in ids
        ):
            parser.error("Expected positive activity ID")
    elif cmd not in STATIC:
        if not start and cmd not in reports.COMMANDS:
            parser.error("Expected ISO date")
        try:
            first = (
                datetime.date.fromisoformat(start)
                if start
                else today - (0 if cmd in ("day", "baseline") else 1) * reports.DAY
            )
            last = datetime.date.fromisoformat(end) if end else first
        except ValueError:
            parser.error("Expected valid ISO date")
        limit = 28 if cmd in ("steps", "stress") else 31
        if not 0 <= (last - first).days < limit:
            parser.error(f"Choose 1–{limit} consecutive days.")
        if cmd in reports.COMMANDS and (first > today or first.year == 1):
            parser.error("Expected a past or current report date after year 1")
        start, end = first.isoformat(), last.isoformat()
    try:
        client = Client(env_only=args.env_only)
        if cmd in reports.COMMANDS:
            result = reports.report(
                client, cmd, first, args.days or 7, today, args.timezone or "system local", args.sport
            )
        elif cmd == "compare-activities":
            result = reports.compare_activities(client, start, end)
        elif cmd == "download":
            result = client.download(start, args.output)
        else:
            result = client.fetch(cmd, start, end, today.isoformat())
            if fields:
                result = project(result, fields)
        output = json.dumps(result, allow_nan=False, separators=(",", ":"))
        client.protect(output)
        print(reports.format_check(result, client.from_keychain) if cmd == "check" and not args.json else output)
        if cmd in reports.COMMANDS and result["errors"]:
            parser.exit(2)
    except GarminError as exc:
        if cmd == "check" and not args.json:
            parser.exit(1, f"Garmin connection check failed. {exc}\nNo key was saved by this check.\n")
        parser.exit(1, f"{exc}\n")
    except (ValueError, RecursionError, OverflowError):
        parser.exit(1, "Invalid Garmin data.\n")
    except FileExistsError:
        parser.exit(1, "Output already exists. Choose a new file.\n")
    except OSError:
        parser.exit(1, "Local file or TLS operation failed.\n")


if __name__ == "__main__":
    main()
