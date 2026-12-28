import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import validate


@pytest.fixture
def root(tmp_path):
    (tmp_path / "local").mkdir()
    return tmp_path


@pytest.mark.parametrize("source", ["./local", {"source": "github", "repo": "owner/some-plugin"}])
def test_accepts_local_and_github_sources(root, source):
    assert validate.marketplace_errors([{"name": "one", "source": source}], root) == []


@pytest.mark.parametrize(
    "source",
    [
        None,
        "",
        "./missing",
        "../outside",
        ["./local"],
        {"source": "github"},
        {"source": "github", "repo": 5},
        {"source": "github", "repo": "no-owner"},
        {"source": "github", "repo": "https://github.com/owner/repo"},
        {"source": "unknown", "repo": "owner/repo"},
    ],
)
def test_rejects_bad_sources(root, source):
    (root.parent / "outside").mkdir(exist_ok=True)
    assert len(validate.marketplace_errors([{"name": "one", "source": source}], root)) == 1


def test_rejects_missing_and_duplicate_names(root):
    entries = [{"source": "./local"}, {"name": "one", "source": "./local"}, {"name": "one", "source": "./local"}]
    assert len(validate.marketplace_errors(entries, root)) == 2


@pytest.fixture
def plugin(root):
    folder = root / "local"
    (folder / ".claude-plugin").mkdir()
    (folder / ".claude-plugin" / "plugin.json").write_text('{"name": "local", "version": "1.0.0"}')
    (folder / "skills" / "local").mkdir(parents=True)
    return folder


ENTRY = [{"name": "local", "source": "./local"}]


def test_a_plugin_with_a_matching_manifest_passes(root, plugin):
    assert validate.plugin_errors(ENTRY, root) == []


def test_a_plugin_has_no_separate_setup_command(root, plugin):
    (plugin / "skills" / "local-init").mkdir()
    errors = validate.plugin_errors(ENTRY, root)
    assert len(errors) == 1 and "local-init" in errors[0]


def test_the_entry_name_matches_the_plugin_manifest(root, plugin):
    (plugin / ".claude-plugin" / "plugin.json").write_text('{"name": "other"}')
    assert len(validate.plugin_errors(ENTRY, root)) == 1


def test_a_plugin_without_a_readable_manifest_fails(root, plugin):
    (plugin / ".claude-plugin" / "plugin.json").write_text("{")
    assert len(validate.plugin_errors(ENTRY, root)) == 1


def test_a_github_plugin_is_checked_in_its_own_repo(root):
    assert validate.plugin_errors([{"name": "x", "source": {"source": "github", "repo": "a/x"}}], root) == []


def test_subpowers_runs_nothing_when_a_turn_ends():
    plugin = Path(validate.__file__).resolve().parent.parent / "subpowers"
    claude = json.loads((plugin / "hooks" / "hooks.json").read_text())["hooks"]
    antigravity = json.loads((plugin / "hooks.json").read_text())["subpowers"]
    assert "PreToolUse" in claude and "PreToolUse" in antigravity
    assert not {"Stop", "SubagentStop"} & {*claude, *antigravity}
