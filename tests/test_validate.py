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
