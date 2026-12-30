"""Package the public chat skill without local executables, caches or credentials."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
ENTRY = "garmin-activities/SKILL.md"


def build(target):
    source = (ROOT / "chat" / ENTRY).read_bytes()
    with ZipFile(target, "w") as archive:
        entry = ZipInfo(ENTRY)
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, source)


if __name__ == "__main__":
    build(ROOT / "garmin-activities.zip")
