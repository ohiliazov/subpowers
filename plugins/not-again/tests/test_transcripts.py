import json
import os

import pytest
import transcripts


def write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in records) + "\n")
    os.utime(path, (1, 1))


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    (tmp_path / "app").mkdir()
    (tmp_path / "app-other").mkdir()
    return tmp_path


def user(home, uid, content, **extra):
    base = {
        "type": "user",
        "uuid": uid,
        "cwd": str(home / "app"),
        "timestamp": "2026-12-01T10:00:00Z",
        "version": "2.1",
    }
    return {**base, "message": {"role": "user", "content": content}, **extra}


def agent(uid, *blocks):
    return {
        "type": "assistant",
        "uuid": uid,
        "timestamp": "2026-12-01T10:01:00Z",
        "message": {"model": "m1", "content": list(blocks)},
    }


def claude(home, name, records):
    write(home / "claude/projects/p" / f"{name}.jsonl", records)


def codex(home, name, records, source="vscode"):
    meta = {
        "type": "session_meta",
        "payload": {"id": name, "cwd": str(home / "app"), "source": source, "cli_version": "0.1"},
    }
    write(home / "codex/sessions/2026/12/01" / f"rollout-{name}.jsonl", [meta, *records])


def item(**payload):
    return {"type": "response_item", "timestamp": "2026-12-02T10:00:00Z", "payload": payload}


def said(role, text, uid=None):
    return item(type="message", role=role, id=uid, content=[{"type": "input_text", "text": text}])


def rows(home, capsys, *extra):
    assert transcripts.main(["list", "--project", str(home / "app"), "--json", *extra]) == 0
    return json.loads(capsys.readouterr().out)


def show(home, capsys, session, *extra):
    assert transcripts.main(["show", "--project", str(home / "app"), "--session", session, *extra]) == 0
    return capsys.readouterr().out


def test_counts_only_what_the_person_wrote_in_claude(home, capsys):
    claude(
        home,
        "aaa",
        [
            user(home, "1", "fix the login", origin={"kind": "human"}),
            agent(
                "2", {"type": "text", "text": "On it"}, {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}
            ),
            user(home, "3", [{"type": "tool_result", "is_error": True, "content": "boom"}]),
            user(home, "4", "hook text", isMeta=True),
            user(home, "5", "sub", isSidechain=True),
            user(home, "6", "carry on", origin={"kind": "auto-continuation"}),
            user(home, "7", "<local-command-stdout>x</local-command-stdout>"),
            user(home, "8", "summary", isCompactSummary=True),
            user(home, "9", "[Request interrupted by user]"),
            user(home, "10", "<command-name>/deploy</command-name><command-args>staging</command-args>"),
            {
                "type": "attachment",
                "uuid": "11",
                "attachment": {"type": "queued_command", "prompt": "also logs", "commandMode": "prompt"},
            },
            {
                "type": "attachment",
                "uuid": "12",
                "attachment": {"type": "queued_command", "prompt": "x", "commandMode": "task-notification"},
            },
        ],
    )
    [row] = rows(home, capsys)
    assert (row["human_turns"], row["tool_calls"], row["interruptions"]) == (3, 1, 1)
    brief = show(home, capsys, "aaa", "--brief")
    assert "[USER L1]" in brief and "[ERROR L3]" in brief and "[TOOL" not in brief
    text = show(home, capsys, "aaa")
    assert "[USER L1] fix the login" in text
    assert "[ERROR L3] boom" in text
    assert "[USER L10] /deploy staging" in text
    assert "[USER L11] also logs" in text
    assert "[USER L6]" not in text and "[USER L5]" not in text


def test_reads_codex_and_skips_its_own_reviewer(home, capsys):
    codex(
        home,
        "ccc",
        [
            {"type": "turn_context", "payload": {"model": "gpt"}},
            said("user", "# AGENTS.md instructions for /x"),
            said("user", "<environment_context>x</environment_context>"),
            said("user", "# Context from my IDE setup:\nfile\n## My request for Codex:\nadd a test"),
            said("assistant", "Done"),
            item(type="function_call", name="shell", arguments='{"cmd":"pytest"}'),
            item(type="function_call_output", output="3 passed"),
        ],
    )
    codex(home, "guard", [said("user", "review this")], source={"subagent": {"other": "guardian"}})
    [row] = rows(home, capsys)
    assert (row["session"], row["human_turns"], row["models"]) == ("ccc", 1, ["gpt"])
    text = show(home, capsys, "ccc")
    assert "] add a test" in text and "IDE setup" not in text
    assert "3 passed" in text


def test_other_projects_stay_out_and_worktrees_can_be_added(home, capsys):
    claude(home, "in", [user(home, "1", "a")])
    claude(home, "out", [user(home, "2", "b", cwd=str(home / "app-other"))])
    assert [r["session"] for r in rows(home, capsys)] == ["in"]
    assert len(rows(home, capsys, "--also", str(home / "app-other"))) == 2


def test_resumed_turns_are_marked_once(home, capsys):
    claude(home, "a1", [user(home, "1", "first")])
    claude(home, "b2", [user(home, "1", "first"), user(home, "2", "second", timestamp="2026-12-03T10:00:00Z")])
    assert [r["copied_turns"] for r in rows(home, capsys)] == [[], [1]]
    assert "Turn 1 (copied" in show(home, capsys, "b2")


SECRETS = [
    "sk-" + "a1B2" * 8,
    "ghp_" + "Z9" * 18,
    "AKIA" + "ABCD1234" * 2,
    "Authorization: Bearer " + "q" * 24,
    "postgres://bob:" + "hunter22" + "@db/x",
    'DB_PASSWORD="' + "correcthorse" + '"',
    '{"api_key": "' + "zzzzyyyyxxxx" + '"}',
    "-----BEGIN RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----",
]


@pytest.mark.parametrize("secret", SECRETS)
def test_secrets_are_hidden_even_when_text_is_cut(home, capsys, secret):
    claude(
        home,
        "s",
        [
            user(home, "1", "x " + secret + " " + "y" * 900),
            agent("2", {"type": "tool_use", "name": "Bash", "input": {"command": "echo " + secret}}),
        ],
    )
    text = show(home, capsys, "s", "--max-chars", "60") + show(home, capsys, "s")
    assert "[redacted" in text
    for leaked in ("a1B2a1B2", "Z9Z9Z9", "ABCD1234", "qqqqqq", "hunter22", "correcthorse", "zzzzyyyy", "MIIabc"):
        assert leaked not in text


def test_ordinary_text_is_not_redacted():
    text = "the token budget is 4000 and task-list-item-number-twelve stays; see https://example.com/a?b=c"
    assert transcripts.clean(text) == text


def test_terminal_escapes_are_removed():
    assert transcripts.clean("a\x1b[31mb\x07") == "a[31mb"


def test_damaged_lines_are_reported(home, capsys):
    claude(home, "d", [user(home, "1", "a"), "{broken", "[1]"])
    assert rows(home, capsys)[0]["damaged_lines"] == 2


def test_date_window_and_turn_range(home, capsys):
    claude(home, "d", [user(home, "1", "one"), user(home, "2", "two"), user(home, "3", "three")])
    assert rows(home, capsys, "--since", "2026-12-02") == []
    assert len(rows(home, capsys, "--since", "2026-12-01", "--until", "2026-12-02")) == 1
    text = show(home, capsys, "d", "--turns", "2-9")
    assert "two" in text and "three" in text and "one" not in text.split("## Turn", 1)[1]


@pytest.mark.parametrize("args", [["--session", "zzz"], ["--session", "d"], ["--session", "d1", "--turns", "5"]])
def test_bad_requests_fail_with_a_reason(home, capsys, args):
    claude(home, "d1", [user(home, "1", "a")])
    claude(home, "d2", [user(home, "2", "a")])
    assert transcripts.main(["show", "--project", str(home / "app"), *args]) == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_missing_project_folder_fails(home, capsys):
    assert transcripts.main(["list", "--project", str(home / "nope")]) == 1
    assert "not a folder" in capsys.readouterr().err
