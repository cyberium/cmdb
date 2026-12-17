"""Version of the cmdb database: `db/VERSION` holds `MAJOR.MINOR` (e.g. `1.0`), the version of the base in `db/`.

MINOR: a new consolidation of the pending updates (`tools/db.py consolidate`, every week by the workflow `weekly`),
or a schema addition that a core of this major still reads correctly. MAJOR: anything a core of the previous major
cannot read (renamed or removed column, changed meaning or unit): chosen by the maintainer
(`tools/db.py consolidate --major`). A core follows one major: the release `v<major>` holds latest.json (newest stable
release of that major) and nightly.json.
"""
from __future__ import annotations

import re
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parent.parent / "db/VERSION"
_FORM = re.compile(r"(\d+)\.(\d+)")


def read_text(value: str, where: str = "version") -> tuple[int, int]:
    m = _FORM.fullmatch(value.strip())
    if not m or int(m.group(1)) < 1:
        raise ValueError(f"{where}: {value!r} is not MAJOR.MINOR (major >= 1)")
    return int(m.group(1)), int(m.group(2))


def read(path: Path = VERSION_FILE) -> tuple[int, int]:
    return read_text(path.read_text(encoding="utf-8"), str(path))


def write(major: int, minor: int, path: Path = VERSION_FILE) -> None:
    path.write_text(f"{major}.{minor}\n", encoding="utf-8")


def text(major: int, minor: int) -> str:
    return f"{major}.{minor}"
