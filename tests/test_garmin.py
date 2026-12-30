import io
import json
import os
import runpy
import shutil
import subprocess
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

main = runpy.run_path(str(Path(__file__).resolve().parents[1] / "plugins/garmin/skills/garmin/scripts/garmin.py"))[
    "main"
]
DAY = "2026-06-07"


def reply(body=b"private", status=200):
    return Mock(status=status, length=0, read=Mock(return_value=body))


@pytest.fixture
def connection(monkeypatch):
    monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", "test-key")
    with patch("http.client.HTTPSConnection") as factory:
        yield factory


@pytest.mark.parametrize(
    "resource,path",
    [
        ("sleep", "/sleep-service/sleep/dailySleepSummariesByDate?startDate=2026-06-07&endDate=2026-06-07"),
        ("daily", "/usersummary-service/v2/dailysummaries?startDate=2026-06-07&endDate=2026-06-07"),
        ("hrv", "/hrv-service/hrv/daily/2026-06-07/2026-06-07"),
        ("weight", "/weight-service/weight/range/2026-06-07/2026-06-07?includeAll=true"),
    ],
)
def test_read(connection, capsys, resource, path):
    conn = connection.return_value
    conn.getresponse.side_effect = [reply(b"test.token.value\n"), reply(b'{"value":12}')]
    main([resource, DAY])
    assert json.loads(capsys.readouterr().out) == {"value": 12}
    assert [c.args for c in connection.call_args_list] == [("personal.connectapi.garmin.com",)] * 2
    post, get = conn.request.call_args_list
    assert post.args == ("POST", "/personalapitoken-service/personal-api/personal-api-key/token")
    assert post.kwargs["headers"]["Authorization"] == "ApiKey test-key"
    assert get.args == ("GET", path)
    assert get.kwargs["headers"]["Authorization"] == "Bearer test.token.value"


@pytest.mark.parametrize("duplicate", [True, False])
def test_pages(connection, capsys, duplicate):
    rows = [{"activityId": i} for i in range(100)]
    connection.return_value.getresponse.side_effect = [
        reply(b"token"),
        reply(json.dumps(rows).encode()),
        reply(json.dumps(rows).encode() if duplicate else b"[]"),
    ]
    if duplicate:
        with pytest.raises(SystemExit):
            main(["activities", DAY])
        assert not capsys.readouterr().out
    else:
        main(["activities", DAY])
        assert json.loads(capsys.readouterr().out) == rows
    assert "start=100&limit=100" in connection.return_value.request.call_args.args[1]


@pytest.mark.parametrize(
    "failure",
    [reply(status=s) for s in (302, 403, 429, 500)] + [reply(), TimeoutError("private"), reply(b"[]", 206)],
)
def test_failure(connection, capsys, failure):
    connection.return_value.getresponse.side_effect = [reply(b"secret-token"), failure]
    with pytest.raises(SystemExit) as exc:
        main(["daily", DAY])
    assert exc.value.code == 1
    output = capsys.readouterr()
    assert not output.out and output.err
    assert all(value not in output.err for value in ("private", "test-key", "secret-token"))
    assert connection.call_count == 2


def test_reject_before_network(connection, monkeypatch):
    for end in ("2026-06-06", "2026-07-08", "invalid"):
        with pytest.raises(SystemExit):
            main(["sleep", DAY, end])
    for key in ("", "bad\nheader"):
        monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", key)
        with pytest.raises(SystemExit):
            main(["sleep", DAY])
    connection.assert_not_called()


@pytest.mark.parametrize("body", [b'{"field":"test-key"}', rb'{"secret\u002dtoken":1}'])
def test_block_echoed_credentials(connection, capsys, body):
    conn = connection.return_value
    conn.getresponse.side_effect = [reply(b"secret-token"), reply(body)]
    with pytest.raises(SystemExit) as exc:
        main(["sleep", DAY])
    assert exc.value.code == 1
    output = capsys.readouterr()
    assert not output.out
    assert "test-key" not in output.err and "secret-token" not in output.err


def data(obj):
    return reply(json.dumps(obj).encode())


def test_retry_once(connection, capsys):
    conn = connection.return_value
    conn.getresponse.side_effect = [reply(b"old-token"), reply(status=401), reply(b"new-token"), data([])]
    main(["sleep", DAY])
    assert json.loads(capsys.readouterr().out) == []
    assert conn.request.call_args.kwargs["headers"]["Authorization"] == "Bearer new-token"
    assert conn.request.call_args_list[1].args == conn.request.call_args_list[3].args


def test_repeated_rejection_stops(connection):
    conn = connection.return_value
    conn.getresponse.side_effect = [reply(b"old-token"), reply(status=401), reply(b"new-token"), reply(status=401)]
    with pytest.raises(SystemExit) as exc:
        main(["daily", DAY])
    assert exc.value.code == 1 and connection.call_count == 4


def test_check_private_partial(connection, capsys):
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data({"data": [{"calendarDate": DAY, "secret": 98765}]}),
        reply(status=500),
        data({"hrvSummaries": []}),
        reply(status=429),
    ]
    with pytest.raises(SystemExit) as exc:
        main(["check", DAY, "--json"])
    output = capsys.readouterr().out
    assert exc.value.code == 2 and "98765" not in output
    result = json.loads(output)
    assert set(result["errors"]) == {"sleep", "activities"}
    assert result["sources"]["hrv"]["status"] == "empty"
    assert result["sources"]["daily"]["records"] == 1


def test_stop_on_rate_limit(connection, capsys):
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), reply(status=429)]
    with pytest.raises(SystemExit):
        main(["day", DAY])
    assert connection.call_count == 2
    assert len(json.loads(capsys.readouterr().out)["errors"]) == 4


def test_periods(connection, capsys):
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data(
            {
                "data": [
                    {"calendarDate": DAY, "stress": {"avgLevel": -1}, "movement": {"steps": {"value": 0}}},
                    {"calendarDate": "2026-06-06", "includesWellnessData": False, "movement": {"steps": {"value": 43}}},
                ]
            }
        ),
        data(
            [
                {"calendarDate": DAY, "sleepTimeSeconds": 28800},
                {"calendarDate": "2026-05-31", "sleepTimeSeconds": 21600},
            ]
        ),
        data({"hrvSummaries": [{"calendarDate": DAY, "lastNightAvg": 52}]}),
        data(
            [
                {
                    "activityId": 1,
                    "activityType": {"typeKey": "running"},
                    "startTimeLocal": DAY + " 12:00:00",
                    "duration": 1800,
                    "distance": 5000,
                }
            ]
        ),
    ]
    main(["weekly", DAY, "--timezone", "UTC"])
    result = json.loads(capsys.readouterr().out)
    current = result["current"]
    assert current["start"] == "2026-06-01"
    assert current["activities"]["sports"]["running"]["km"] == 5
    assert current["metrics"]["steps"] == {"mean": 0, "observed_days": 1}
    assert current["metrics"]["stress"]["mean"] is None
    assert result["previous_7_days"]["current_minus_prior"] == {"sleep_hours": 2}


def test_select(connection, capsys):
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data({"data": [{"nested": {"a": 4, "gps": 5}, "id": 3}]}),
    ]
    main(["daily", DAY, "--fields", "data.nested.a"])
    assert json.loads(capsys.readouterr().out) == {"data": [{"nested": {"a": 4}}]}


def test_download(connection, tmp_path, capsys):
    output = tmp_path / "local.fit"
    payload = b"\x0c\x10\0\0\x01\0\0\0.FITa\0\0"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("../outside.fit", payload)
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), reply(buf.getvalue())]
    main(["download", "123", "--output", str(output)])
    assert output.read_bytes() == payload
    assert output.stat().st_mode & 0o077 == 0
    assert "FIT" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ["steps", "2026-06-01", "2026-06-29"],
        ["activity", "../123"],
        ["download", "123"],
        ["day", "--timezone", "../UTC"],
        ["profile", DAY],
        ["training", DAY, "--days", "91"],
    ],
)
def test_bad_flags(args, connection):
    with pytest.raises(SystemExit):
        main(args)
    connection.assert_not_called()


SCRIPT = Path(__file__).resolve().parents[1] / "plugins/garmin/skills/garmin/scripts/session-key.sh"


@pytest.mark.parametrize("shell", ["bash", "zsh"])
@pytest.mark.parametrize("typed,expected", [(b"synthetic-only\n", 0), (b"\x04", 1), (b"bad key\n", 1)])
def test_prompt(shell, typed, expected):
    import pty
    import select

    if not shutil.which(shell):
        pytest.skip(f"{shell} not installed")
    master, slave = pty.openpty()
    try:
        with subprocess.Popen(
            [
                shell,
                "-c",
                'source "$1" && printenv GARMIN_PERSONAL_API_KEY | grep -qx synthetic-only',
                "test",
                str(SCRIPT),
            ],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env={"PATH": os.defpath},
        ) as child:
            try:
                assert select.select([master], [], [], 5)[0]
                out = os.read(master, 4096)
                import termios
                import time

                deadline = time.monotonic() + 3
                while termios.tcgetattr(slave)[3] & termios.ECHO:
                    assert time.monotonic() < deadline
                os.write(master, typed)
                assert child.wait(timeout=5) == expected
                while select.select([master], [], [], 0)[0]:
                    out += os.read(master, 4096)
                assert b"synthetic-only" not in out
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        os.close(master)
        os.close(slave)


def test_baseline_windows(connection, capsys):
    responses = [reply(b"fake-token")]
    for empty in ({"data": []}, [], {"hrvSummaries": []}, []):
        responses.extend(data(empty) for _ in range(4))
    connection.return_value.getresponse.side_effect = responses
    main(["baseline", DAY])
    result = json.loads(capsys.readouterr().out)
    assert result["previous_90_days"]["start"] == "2026-03-09"
    assert result["previous_28_days"]["end"] == "2026-06-06"
    assert result["previous_7_days"]["days"] == 7
    assert connection.call_count == 17


def test_training_only(connection, capsys):
    rows = [
        {"activityId": i, "activityType": {"typeKey": sport}, "duration": 1800, "startTimeLocal": DAY + " 07:00:00"}
        for i, sport in enumerate(["cycling", "running"], 1)
    ]
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), data(rows)]
    main(["training", DAY, "--days", "3", "--sport", "running"])
    current = json.loads(capsys.readouterr().out)["current"]
    assert current["activities"]["count"] == 1
    assert current["activities"]["sports"]["running"] == {
        "count": 1,
        "minutes": 30,
        "minutes_missing": 0,
        "km": None,
        "km_missing": 1,
    }
    assert connection.call_count == 2


def test_routes_offline(connection, capsys):
    main(["capabilities"])
    routes = json.loads(capsys.readouterr().out)
    assert len(set(routes["date"] + routes["range"] + routes["no_args"] + routes["id"])) == 28
    connection.assert_not_called()


@pytest.mark.parametrize(
    "args,path",
    [
        (["heart-rate", DAY], "/wellness-service/wellness/dailyHeartRate?date=" + DAY),
        (["daily-detail", DAY], "/usersummary-service/usersummary/daily?calendarDate=" + DAY),
        (["weight-all", DAY], f"/weight-service/weight/all/{DAY}/{DAY}"),
        (["workouts", "42"], "/activity-service/activity/42/workouts"),
        (["zones"], "/biometric-service/heartRateZones/v2"),
        (["steps", DAY], f"/usersummary-service/stats/steps/daily/{DAY}/{DAY}"),
    ],
)
def test_route_arguments(args, path, connection):
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), data([])]
    main(args)
    assert connection.return_value.request.call_args.args == ("GET", path)


def test_invalid_archive(connection, tmp_path):
    output = tmp_path / "local.fit"
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), reply(b"not zip")]
    with pytest.raises(SystemExit):
        main(["download", "123", "--output", str(output)])
    assert not output.exists()


def test_compare_activities(connection, capsys):
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data({"activityId": 4, "summaryDTO": {"duration": 3600, "distance": 6000, "startLongitude": 12}}),
        data({"activityId": 5, "summaryDTO": {"duration": 1800, "distance": 5000, "averageHR": 132}}),
    ]
    main(["compare-activities", "4", "5"])
    output = capsys.readouterr().out
    assert "Longitude" not in output
    assert json.loads(output)["second_minus_first"] == {"minutes": -30, "km": -1}


def test_public_setup_in_installed_path(tmp_path):
    import shlex
    import sys

    home = tmp_path / "Agent's plugin cache"
    shutil.copytree(SCRIPT.parent, home)
    reader = home / "garmin.py"
    setup = subprocess.run(
        [sys.executable, "-I", str(reader), "setup"],
        cwd=tmp_path,
        env={"PATH": os.defpath, "GARMIN_PERSONAL_API_KEY": "synthetic-only"},
        capture_output=True,
        text=True,
        check=True,
    )
    assert "synthetic-only" not in setup.stdout + setup.stderr
    commands = json.loads(setup.stdout)
    assert shlex.split(commands["session"]) == ["source", str(home / SCRIPT.name)]
    assert shlex.split(commands["check"])[1:] == ["-I", str(reader), "check"]
    assert commands["private_check"] == "(" + commands["session"] + " && " + commands["check"] + ")"


def test_public_chat_download(tmp_path):
    root = SCRIPT.parents[3]
    package = root / "garmin-activities.zip"
    rebuilt = tmp_path / package.name
    runpy.run_path(str(root / "build_chat.py"))["build"](rebuilt)
    assert package.read_bytes() == rebuilt.read_bytes()
    with zipfile.ZipFile(package) as archive:
        assert archive.namelist() == ["garmin-activities/SKILL.md"]
        assert archive.testzip() is None


def test_check_plain_language(connection, capsys):
    dates = [f"2026-06-0{i}" for i in range(1, 8)]
    rows = [{"calendarDate": day} for day in dates]
    activities = [{"activityId": i + 1, "startTimeLocal": dates[i % 5]} for i in range(7)]
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data({"data": rows}),
        data(rows),
        data({"hrvSummaries": rows}),
        data(activities),
    ]
    main(["check", DAY])
    output = capsys.readouterr().out
    assert "All four checks passed" in output and "7 activities on 5 days" in output
    assert "did not save your key" in output and "{" not in output


def test_check_no_records(connection, capsys):
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), *[data([]) for _ in range(4)]]
    main(["check", DAY])
    output = capsys.readouterr().out
    assert "connection successful" in output and "No records" in output and "sync your device" in output


@pytest.mark.parametrize("status,expected", [(401, "rejected"), (429, "Wait"), (503, "Try again later")])
def test_check_login_failure(connection, capsys, status, expected):
    connection.return_value.getresponse.side_effect = [reply(status=status)]
    with pytest.raises(SystemExit) as exc:
        main(["check", DAY])
    err = capsys.readouterr().err
    assert exc.value.code == 1 and "check failed" in err and expected in err and "test-key" not in err


def test_partial_plain_language(connection, capsys):
    connection.return_value.getresponse.side_effect = [
        reply(b"fake-token"),
        data([]),
        reply(status=500),
        data([]),
        data([]),
    ]
    with pytest.raises(SystemExit) as exc:
        main(["check", DAY])
    out = capsys.readouterr().out
    assert exc.value.code == 2 and "some checks failed" in out and "Sleep — Garmin could not" in out


def test_mac_keychain_from_new_process(monkeypatch, connection, capsys):
    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), *[data([]) for _ in range(4)]]
    with patch("subprocess.run", return_value=Mock(returncode=0, stdout=b"synthetic-only\n")) as lookup:
        main(["check", DAY])
    assert lookup.call_args.args[0] == [
        "/usr/bin/security",
        "find-generic-password",
        "-s",
        "Subpowers Garmin",
        "-a",
        "personal",
        "-w",
    ]
    assert (
        connection.return_value.request.call_args_list[0].kwargs["headers"]["Authorization"] == "ApiKey synthetic-only"
    )
    output = capsys.readouterr().out
    assert "saved Mac Keychain" in output and "synthetic-only" not in output


@pytest.mark.parametrize("status", [44, 36, 1])
def test_keychain_denied(monkeypatch, connection, capsys, status):
    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    with patch("subprocess.run", return_value=Mock(returncode=status, stdout=b"private")), pytest.raises(SystemExit):
        main(["check", DAY])
    connection.assert_not_called()
    err = capsys.readouterr().err
    assert "Keychain" in err and "private" not in err


def test_mac_setup_does_not_read_or_store(monkeypatch, capsys):
    import shlex

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("subprocess.run") as run:
        main(["setup"])
    run.assert_not_called()
    command = json.loads(capsys.readouterr().out)["connect_mac"]
    assert shlex.split(command.split(" && ")[0])[-3:] == ["-T", "", "-w"]


def test_connect_validate_before_save(monkeypatch, connection, capsys):
    import garmin_desktop as desktop

    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    store = Mock()
    saved = {}
    store.get_password.side_effect = lambda *loc: saved.get(loc)

    def save(service, account, key):
        assert connection.return_value.request.call_count == 1
        saved[service, account] = key

    store.set_password.side_effect = save
    store.delete_password.side_effect = lambda *loc: saved.pop(loc)
    monkeypatch.setattr(desktop, "backend", lambda: store)
    monkeypatch.setattr(desktop, "prompt", lambda: "user-synthetic")
    connection.return_value.getresponse.side_effect = [reply(b"fake-token"), reply(b"second-token"), data([])]
    main(["connect"])
    assert "Saved" in capsys.readouterr().out
    monkeypatch.setattr("sys.platform", "darwin")
    with patch(
        "subprocess.run", return_value=Mock(returncode=0, stdout=saved[desktop.SERVICE, desktop.ACCOUNT].encode())
    ):
        main(["sleep", DAY])
    assert (
        connection.return_value.request.call_args_list[1].kwargs["headers"]["Authorization"] == "ApiKey user-synthetic"
    )
    main(["disconnect"])
    assert not saved
    assert "user-synthetic" not in capsys.readouterr().out


@pytest.mark.parametrize("key", [None, "", "bad key", "rejected-key"])
def test_failed_connection_preserves_key(key, connection, monkeypatch, capsys):
    import garmin_desktop as desktop

    monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    store = Mock()
    store.get_password.return_value = "saved-secret"
    monkeypatch.setattr(desktop, "backend", lambda: store)
    monkeypatch.setattr(desktop, "prompt", lambda: key)
    connection.return_value.getresponse.return_value = reply(status=401)
    with pytest.raises(SystemExit):
        main(["reconnect"])
    store.set_password.assert_not_called()
    if key != "rejected-key":
        connection.assert_not_called()
    err = capsys.readouterr().err
    assert "rejected-key" not in err and "saved-secret" not in err


def test_private_mac_dialog(monkeypatch, capsys):
    import garmin_desktop as desktop

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("subprocess.run", return_value=Mock(returncode=0, stdout=b"hidden-value\n")) as run:
        assert desktop.prompt() == "hidden-value"
    assert "with hidden answer" in run.call_args.args[0][-1]
    assert run.call_args.kwargs["capture_output"]
    assert not capsys.readouterr().out


def test_standalone_mac_skill(tmp_path):
    import sys

    root = SCRIPT.parents[3]
    build = runpy.run_path(str(root / "build_skill.py"))
    package = root / "garmin.zip"
    rebuilt = tmp_path / "garmin.zip"
    build["build"](rebuilt)
    with zipfile.ZipFile(package) as archive, zipfile.ZipFile(rebuilt) as expected:
        assert archive.namelist() == expected.namelist()
        for name in archive.namelist():
            assert archive.read(name) == expected.read(name)
        archive.extractall(tmp_path)
    result = subprocess.run(
        [sys.executable, "-I", str(tmp_path / "garmin/scripts/garmin.py"), "capabilities"],
        cwd=tmp_path,
        env={"PATH": os.defpath},
        capture_output=True,
        check=True,
        text=True,
    )
    assert "activities" in json.loads(result.stdout)["range"]


def test_mac_dialog_cancelled(monkeypatch):
    import garmin_desktop as desktop

    monkeypatch.setattr("sys.platform", "darwin")
    with patch("subprocess.run", return_value=Mock(returncode=1, stderr=b"cancelled (-128)")):
        assert desktop.prompt() is None


def test_environment_across_processes(tmp_path):
    import sys

    marker = "synthetic-private-value"
    for injected in (True, True, False):
        env = {"PATH": os.defpath}
        if injected:
            env["GARMIN_PERSONAL_API_KEY"] = marker
        result = subprocess.run(
            [sys.executable, "-I", str(SCRIPT.with_name("garmin.py")), "environment"],
            check=False,
            env=env,
            cwd=tmp_path,
            text=True,
            capture_output=True,
        )
        assert result.returncode == (0 if injected else 1)
        assert marker not in result.stdout + result.stderr
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("args", [["verify"], ["check"], ["sleep", DAY], ["connect"], ["disconnect"]])
@pytest.mark.parametrize("key", [None, "", "bad\nvalue"])
def test_env_only_never_uses_saved_credentials(connection, monkeypatch, args, key, capsys):
    monkeypatch.setattr("sys.platform", "darwin")
    if key is None:
        monkeypatch.delenv("GARMIN_PERSONAL_API_KEY")
    else:
        monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", key)
    with patch("subprocess.run") as lookup, patch("garmin_desktop.backend") as store, pytest.raises(SystemExit):
        main([*args, "--env-only"])
    lookup.assert_not_called()
    store.assert_not_called()
    connection.assert_not_called()
    assert "bad\nvalue" not in capsys.readouterr().err


def test_verify_env_only_no_health_reads(connection, capsys, monkeypatch):
    monkeypatch.setattr("sys.platform", "darwin")
    connection.return_value.getresponse.return_value = reply(b"private-token")
    with patch("subprocess.run") as lookup:
        main(["verify", "--env-only"])
    lookup.assert_not_called()
    connection.return_value.request.assert_called_once()
    assert connection.return_value.request.call_args.args[0] == "POST"
    result = capsys.readouterr()
    assert "accepted" in result.out and "GARMIN_PERSONAL_API_KEY" in result.out
    assert not result.err and "private-token" not in result.out and "test-key" not in result.out


def test_environment_disconnect_does_not_remove_other_account(connection, capsys):
    with patch("garmin_desktop.disconnect") as delete, pytest.raises(SystemExit):
        main(["disconnect"])
    delete.assert_not_called()
    assert "at its source" in capsys.readouterr().err


def test_network_secret_placeholder_only_used_for_token_exchange(monkeypatch, connection, capsys):
    marker = "synthetic-vault-placeholder"
    monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", marker)
    conn = connection.return_value
    conn.getresponse.side_effect = [reply(b"temporary-token"), data([])]
    main(["sleep", DAY, "--env-only"])
    auth, read = conn.request.call_args_list
    assert auth.kwargs["headers"]["Authorization"] == f"ApiKey {marker}"
    assert read.kwargs["headers"]["Authorization"] == "Bearer temporary-token"
    assert all(call.args[0] == "personal.connectapi.garmin.com" for call in connection.call_args_list)
    assert capsys.readouterr().out == "[]\n"
