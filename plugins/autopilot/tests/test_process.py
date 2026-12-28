import os

import process
import pytest


def test_a_session_is_there_until_its_process_ends(claude):
    session = claude()
    known = process.current()
    assert process.found(known) is True
    session.crash()
    assert process.found(known) is False


def test_another_process_with_the_same_number_is_not_the_session(claude):
    claude()
    assert process.found({**process.current(), "started": "long ago"}) is False


def test_the_start_time_does_not_depend_on_the_time_zone_or_language(claude, monkeypatch):
    claude()
    known = process.current()
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    monkeypatch.setenv("LC_ALL", "uk_UA.UTF-8")
    assert process.current() == known


def test_a_process_of_another_machine_cannot_be_judged(claude):
    session = claude()
    known = {**process.current(), "place": "elsewhere"}
    session.crash()
    assert process.found(known) is None


@pytest.mark.parametrize("known", [None, {}, {"pid": "1"}, {"pid": -1}, {"pid": True}, {"pid": 0}])
def test_a_damaged_record_cannot_be_judged(known):
    if known:
        known = {"place": process.place(), "started": "x", **known}
    assert process.found(known) is None


def test_a_process_whose_start_is_hidden_cannot_be_judged(claude, monkeypatch):
    claude()
    known = process.current()
    monkeypatch.setattr(process, "started", lambda pid: None)
    assert process.found(known) is None


@pytest.mark.parametrize("pid", [None, "", "x", "0", "-5"])
def test_without_a_session_there_is_nothing_to_record(monkeypatch, pid):
    if pid is not None:
        monkeypatch.setenv("CLAUDE_PID", pid)
    assert process.current() is None


def test_a_running_process_of_someone_else_is_there():
    known = {"place": process.place(), "pid": 1, "started": process.started(1)}
    assert process.found(known) in (True, None) and os.getpid() != 1
