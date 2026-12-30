"""Reproducible, allowlisted standalone Mac skill download."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
FILES = (
    "SKILL.md",
    "references/commands.md",
    "references/desktop.md",
    "references/hosts.md",
    "scripts/garmin.py",
    "scripts/garmin_desktop.py",
    "scripts/garmin_reports.py",
    "scripts/session-key.sh",
)


def build(target):
    with ZipFile(target, "w") as archive:
        for relative in FILES:
            source = ROOT / "skills" / "garmin" / relative
            entry = ZipInfo(f"garmin/{relative}")
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build(ROOT / "garmin.zip")
