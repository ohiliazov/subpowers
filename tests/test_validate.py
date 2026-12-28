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
    (folder / "skills" / "local-init").mkdir(parents=True)
    (folder / "skills" / "local-init" / "SKILL.md").write_text("---\nname: local-init\n---\n")
    return folder


ENTRY = [{"name": "local", "source": "./local"}]


def test_a_plugin_with_an_init_skill_passes(root, plugin):
    assert validate.init_errors(ENTRY, root) == []


def test_every_local_plugin_needs_an_init_skill(root, plugin):
    (plugin / "skills" / "local-init" / "SKILL.md").unlink()
    assert validate.init_errors(ENTRY, root) == ["plugin 'local' has no skills/local-init/SKILL.md"]


def test_the_entry_name_matches_the_plugin_manifest(root, plugin):
    (plugin / ".claude-plugin" / "plugin.json").write_text('{"name": "other"}')
    assert len(validate.init_errors(ENTRY, root)) == 1


def test_a_plugin_without_a_readable_manifest_fails(root, plugin):
    (plugin / ".claude-plugin" / "plugin.json").write_text("{")
    assert len(validate.init_errors(ENTRY, root)) == 1


def test_a_github_plugin_is_checked_in_its_own_repo(root):
    assert validate.init_errors([{"name": "x", "source": {"source": "github", "repo": "a/x"}}], root) == []
